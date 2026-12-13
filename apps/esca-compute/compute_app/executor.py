import os
import tempfile
import uuid
import asyncio
from abc import ABC, abstractmethod
from typing import List, Optional

DEFAULT_RUNNER_IMAGE = "python:3.12-slim"
DEFAULT_K8S_CPU_REQUEST = "125m"
DEFAULT_K8S_CPU_LIMIT = "500m"
DEFAULT_K8S_MEMORY_REQUEST = "128Mi"
DEFAULT_K8S_MEMORY_LIMIT = "128Mi"


def _str_env(name: str, default: str) -> str:
    val = os.getenv(name, "").strip()
    return val or default


def _optional_int_env(name: str) -> Optional[int]:
    val = os.getenv(name, "").strip()
    if not val:
        return None
    try:
        parsed = int(val)
    except ValueError as exc:
        raise ValueError(f"Environment variable {name} must be a non-negative integer, got {val!r}") from exc
    if parsed < 0:
        raise ValueError(f"Environment variable {name} must be a non-negative integer, got {parsed}")
    return parsed

class ExecutionResult:
    def __init__(self, success: bool, stdout: str = "", stderr: str = "", error: str = None, logs: List[str] = None):
        self.success = success
        self.stdout = stdout
        self.stderr = stderr
        self.error = error
        self.logs = logs or []

class BaseExecutor(ABC):
    @abstractmethod
    async def run_python(self, code: str, data_url: str, api_key: str) -> ExecutionResult:
        pass

    def wrap_code(self, code: str, data_url: str, api_key: str) -> str:
        # Indent the user code and strip leading/trailing whitespace
        # Since the 'try' block in the template is indented by 4 spaces, 
        # the code itself needs 8 spaces total.
        lines = code.strip().splitlines()
        indented_code = "\n".join(["        " + line for line in lines])
        # If the code is empty, add a pass statement
        if not indented_code:
            indented_code = "        pass"
        
        return f"""
import urllib.request
import sys
import traceback

DATA_URL = "{data_url}"
API_KEY = "{api_key}"

def get_data():
    try:
        req = urllib.request.Request(DATA_URL)
        # Only add Bearer token if this isn't a presigned URL (e.g. S3)
        if "X-Amz-Algorithm" not in DATA_URL and "Signature" not in DATA_URL:
            req.add_header("Authorization", f"Bearer {{API_KEY}}")
        with urllib.request.urlopen(req) as response:
            return response.read()
    except Exception as e:
        print(f"Error fetching data: {{e}}", file=sys.stderr)
        traceback.print_exc()
        raise

if __name__ == "__main__":
    try:
{indented_code}
    except Exception as e:
        print(f"Error executing user code: {{e}}", file=sys.stderr)
        traceback.print_exc()
        sys.exit(1)
"""

class SubprocessExecutor(BaseExecutor):
    async def run_python(self, code: str, data_url: str, api_key: str) -> ExecutionResult:
        wrapped_code = self.wrap_code(code, data_url, api_key)
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write(wrapped_code)
            tmp_path = f.name

        try:
            # We use the current python interpreter
            proc = await asyncio.create_subprocess_exec(
                sys.executable, tmp_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, stderr = await proc.communicate()
            
            success = proc.returncode == 0
            return ExecutionResult(
                success=success,
                stdout=stdout.decode(),
                stderr=stderr.decode(),
                error=None if success else f"Exit code {proc.returncode}"
            )
        except Exception as e:
            return ExecutionResult(success=False, error=str(e))
        finally:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)

class DockerExecutor(BaseExecutor):
    def __init__(self):
        import docker
        self.client = docker.from_env()
        self.image = "python:3.12-slim"
        # Ensure image exists
        try:
            self.client.images.get(self.image)
        except:
            print(f"Pulling {self.image}...")
            self.client.images.pull(self.image)

    async def run_python(self, code: str, data_url: str, api_key: str) -> ExecutionResult:
        import docker
        wrapped_code = self.wrap_code(code, data_url, api_key)
        
        container_name = f"esca-runner-{uuid.uuid4().hex[:8]}"
        
        try:
            # Run container
            # We need to make sure it can reach the broker.
            # Usually, sibling containers are on the same bridge network.
            # In docker-compose, they are on a custom network.
            
            # We'll try to detect the network of the current container
            import socket
            hostname = socket.gethostname()
            try:
                this_container = self.client.containers.get(hostname)
                networks = list(this_container.attrs['NetworkSettings']['Networks'].keys())
                network = networks[0] if networks else "bridge"
            except:
                network = "bridge"

            container = self.client.containers.run(
                self.image,
                command=["python", "-c", wrapped_code],
                name=container_name,
                network=network,
                detach=True,
                mem_limit="128m",
                nano_cpus=500000000, # 0.5 CPU
                cap_drop=["ALL"],
                security_opt=["no-new-privileges"],
                user="1000:1000"
            )
            
            # Wait for completion
            result = container.wait(timeout=30)
            logs_stdout = container.logs(stdout=True, stderr=False).decode()
            logs_stderr = container.logs(stdout=False, stderr=True).decode()
            
            success = result['StatusCode'] == 0
            return ExecutionResult(
                success=success,
                stdout=logs_stdout,
                stderr=logs_stderr,
                error=None if success else f"Container exited with {result['StatusCode']}"
            )
        except Exception as e:
            return ExecutionResult(success=False, error=str(e))
        finally:
            try:
                c = self.client.containers.get(container_name)
                c.remove(force=True)
            except:
                pass

class K8sExecutor(BaseExecutor):
    def __init__(self):
        from kubernetes import client, config
        try:
            config.load_incluster_config()
        except:
            config.load_kube_config()
        self.v1 = client.CoreV1Api()
        self.namespace = _str_env("K8S_NAMESPACE", "default")
        self.image = _str_env("K8S_RUNNER_IMAGE", DEFAULT_RUNNER_IMAGE)
        self.image_pull_secret = os.getenv("K8S_IMAGE_PULL_SECRET", "").strip() or None
        self.cpu_request = _str_env("K8S_RUNNER_CPU_REQUEST", DEFAULT_K8S_CPU_REQUEST)
        self.cpu_limit = _str_env("K8S_RUNNER_CPU_LIMIT", DEFAULT_K8S_CPU_LIMIT)
        self.memory_request = _str_env("K8S_RUNNER_MEMORY_REQUEST", DEFAULT_K8S_MEMORY_REQUEST)
        self.memory_limit = _str_env("K8S_RUNNER_MEMORY_LIMIT", DEFAULT_K8S_MEMORY_LIMIT)
        self.run_as_user = _optional_int_env("K8S_RUN_AS_USER")
        self.run_as_group = _optional_int_env("K8S_RUN_AS_GROUP")
        self.fs_group = _optional_int_env("K8S_FS_GROUP")

    def _build_pod_spec(self, pod_name: str, wrapped_code: str):
        from kubernetes import client

        container_sc_kwargs = {
            "run_as_non_root": True,
            "allow_privilege_escalation": False,
            "capabilities": client.V1Capabilities(drop=["ALL"]),
        }
        if self.run_as_user is not None:
            container_sc_kwargs["run_as_user"] = self.run_as_user
        if self.run_as_group is not None:
            container_sc_kwargs["run_as_group"] = self.run_as_group

        pod_sc = None
        if any(v is not None for v in (self.run_as_user, self.run_as_group, self.fs_group)):
            pod_sc_kwargs = {"run_as_non_root": True}
            if self.run_as_user is not None:
                pod_sc_kwargs["run_as_user"] = self.run_as_user
            if self.run_as_group is not None:
                pod_sc_kwargs["run_as_group"] = self.run_as_group
            if self.fs_group is not None:
                pod_sc_kwargs["fs_group"] = self.fs_group
            pod_sc = client.V1PodSecurityContext(**pod_sc_kwargs)

        pod_spec_kwargs = {
            "restart_policy": "Never",
            "containers": [
                client.V1Container(
                    name="runner",
                    image=self.image,
                    command=["python", "-c", wrapped_code],
                    resources=client.V1ResourceRequirements(
                        requests={"cpu": self.cpu_request, "memory": self.memory_request},
                        limits={"cpu": self.cpu_limit, "memory": self.memory_limit},
                    ),
                    security_context=client.V1SecurityContext(**container_sc_kwargs),
                )
            ],
        }
        if pod_sc is not None:
            pod_spec_kwargs["security_context"] = pod_sc
        if self.image_pull_secret:
            pod_spec_kwargs["image_pull_secrets"] = [
                client.V1LocalObjectReference(name=self.image_pull_secret)
            ]

        return client.V1Pod(
            metadata=client.V1ObjectMeta(name=pod_name),
            spec=client.V1PodSpec(**pod_spec_kwargs),
        )

    async def run_python(self, code: str, data_url: str, api_key: str) -> ExecutionResult:
        wrapped_code = self.wrap_code(code, data_url, api_key)
        pod_name = f"esca-runner-{uuid.uuid4().hex[:8]}"
        pod_spec = self._build_pod_spec(pod_name, wrapped_code)
        
        try:
            self.v1.create_namespaced_pod(namespace=self.namespace, body=pod_spec)
            
            # Poll for completion
            pod = None
            for _ in range(120): # 60 seconds
                pod = self.v1.read_namespaced_pod(name=pod_name, namespace=self.namespace)
                if pod.status.phase in ["Succeeded", "Failed"]:
                    break
                await asyncio.sleep(0.5)
            
            if not pod or pod.status.phase not in ["Succeeded", "Failed"]:
                return ExecutionResult(success=False, error="Pod execution timed out")

            # Fetch logs
            try:
                logs = self.v1.read_namespaced_pod_log(name=pod_name, namespace=self.namespace)
            except Exception as e:
                logs = f"Error fetching logs: {str(e)}"

            success = pod.status.phase == "Succeeded"
            return ExecutionResult(
                success=success,
                stdout=logs,
                error=None if success else f"Pod failed with phase: {pod.status.phase}"
            )
        except Exception as e:
            return ExecutionResult(success=False, error=str(e))
        finally:
            try:
                self.v1.delete_namespaced_pod(name=pod_name, namespace=self.namespace)
            except:
                pass

import sys # Needed for sys.executable in SubprocessExecutor
