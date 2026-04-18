from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.api.deps import get_esca_client
from esca_sdk import EscaClient
from e2b import Sandbox
import json

router = APIRouter()

class ExecutionRequest(BaseModel):
    esca_id: str
    code: str
    instructions: Optional[str] = None

@router.post("/execute")
async def execute_code(
    req: ExecutionRequest,
    esca: EscaClient = Depends(get_esca_client)
):
    # 1. Fetch metadata/url from broker
    # We call the new /url endpoint I added to the broker
    try:
        url_resp = await esca.client.get(f"/esca/{req.esca_id}/url")
        if url_resp.status_code == 200:
            data_url = url_resp.json().get("url")
        else:
            # Fallback or error if not S3
            data_url = f"{esca.base_url}/esca/{req.esca_id}"
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to reach broker: {str(e)}")

    # 2. Spawn e2b sandbox
    # Note: Requires E2B_API_KEY environment variable if not local
    try:
        # We'll use a simple sandbox flow. 
        # In a real scenario, we'd inject the data_url as an environment variable or a pre-download script.
        sandbox = Sandbox()
        
        # We can inject the URL into the sandbox environment
        # e2b allows running shell commands and python code
        
        # Example of injecting the URL and running the code
        # We'll wrap the user's code to fetch the data if it needs to
        wrapped_code = f"""
import requests
import pandas as pd
import io

DATA_URL = "{data_url}"
# Simple helper to get the data
def get_data():
    r = requests.get(DATA_URL)
    r.raise_for_status()
    return r.content

{req.code}
"""
        
        execution = sandbox.run_python(wrapped_code)
        
        if execution.error:
            result = {
                "success": False,
                "error": execution.error.message,
                "stdout": execution.stdout,
                "stderr": execution.stderr
            }
        else:
            # We would also capture artifacts (logs, files, etc)
            # For now, just return the results from stdout/logs
            result = {
                "success": True,
                "stdout": execution.stdout,
                "stderr": execution.stderr,
                "logs": [log.message for log in execution.logs.stdout]
            }
            
        sandbox.close()
        
        # 3. Post summary/result back to broker if needed
        # The architecture says "output summarized results back to the system"
        # We'll save the stdout as a new Esca ID
        if result["success"] and result["stdout"]:
            save_resp = await esca.save_data(result["stdout"].encode("utf-8"))
            result["result_esca_id"] = save_resp.get("esca_id")
            
        return result

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Sandbox execution failed: {str(e)}")
