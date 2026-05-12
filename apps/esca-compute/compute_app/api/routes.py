from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from compute_app.api.deps import get_esca_client
from esca_sdk import EscaClient
from compute_app.config import settings
from compute_app.executor import DockerExecutor, K8sExecutor, SubprocessExecutor
import os
import json

from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

router = APIRouter(tags=["Execution"])
security = HTTPBearer()

class ExecutionRequest(BaseModel):
    esca_id: str
    code: str
    instructions: Optional[str] = None

@router.post("/execute")
async def execute_code(
    req: ExecutionRequest,
    auth: HTTPAuthorizationCredentials = Depends(security),
    esca: EscaClient = Depends(get_esca_client)
):
    api_key = auth.credentials
    # Use the user's API key for broker calls instead of the internal one
    esca.client.headers["Authorization"] = f"Bearer {api_key}"
    
    # 1. Fetch metadata/url from broker
    try:
        url_resp = await esca.client.get(f"/storage/{req.esca_id}/url")
        if url_resp.status_code == 200:
            data_url = url_resp.json().get("url")
        else:
            # Fallback for non-S3 tiers: use the internal broker URL
            # When running in Docker, esca.base_url is http://esca-broker:7000
            # which is reachable from sibling containers on the same network.
            data_url = f"{esca.base_url}/storage/{req.esca_id}"
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reach broker: {str(e)}")

    # 2. Determine and run execution mode
    mode = settings.COMPUTE_MODE
    if mode == "AUTO":
        if os.getenv("KUBERNETES_SERVICE_HOST"):
            mode = "K8S"
        elif os.path.exists("/var/run/docker.sock"):
            mode = "DOCKER"
        elif settings.E2B_API_KEY:
            mode = "E2B"
        else:
            mode = "SUBPROCESS"

    try:
        if mode == "E2B":
            from e2b import Sandbox
            sandbox = await Sandbox.create(api_key=settings.E2B_API_KEY)
            # Wrap code for e2b
            wrapped_code = f"""
import urllib.request
import sys

DATA_URL = "{data_url}"
API_KEY = "{api_key}"

def get_data():
    req = urllib.request.Request(DATA_URL)
    req.add_header("Authorization", f"Bearer {{API_KEY}}")
    with urllib.request.urlopen(req) as response:
        return response.read()

{req.code}
"""
            execution = await sandbox.run_python(wrapped_code)
            result = {
                "success": not execution.error,
                "stdout": execution.stdout,
                "stderr": execution.stderr,
                "error": execution.error.message if execution.error else None,
                "logs": [log.message for log in execution.logs.stdout]
            }
            await sandbox.close()
        
        else:
            if mode == "K8S":
                executor = K8sExecutor()
            elif mode == "DOCKER":
                executor = DockerExecutor()
            else:
                executor = SubprocessExecutor()
            
            exec_result = await executor.run_python(req.code, data_url, api_key)
            result = {
                "success": exec_result.success,
                "stdout": exec_result.stdout,
                "stderr": exec_result.stderr,
                "error": exec_result.error,
                "logs": exec_result.logs
            }

        # 3. Post summary/result back to broker if needed
        if result["success"] and result["stdout"]:
            try:
                save_resp = await esca.save_data(result["stdout"].encode("utf-8"))
                result["result_esca_id"] = save_resp.get("esca_id")
            except:
                # Non-critical if we can't save the result
                pass
            
        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Execution failed ({mode}): {str(e)}")
