import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from compute_app.executor import SubprocessExecutor, DockerExecutor, K8sExecutor, ExecutionResult

@pytest.mark.asyncio
async def test_subprocess_executor_success():
    executor = SubprocessExecutor()
    code = "print('hello')"
    data_url = "http://test/1"
    api_key = "key"
    
    mock_proc = AsyncMock()
    mock_proc.communicate.return_value = (b"hello\n", b"")
    mock_proc.returncode = 0
    
    with patch("asyncio.create_subprocess_exec", return_value=mock_proc) as mock_exec:
        result = await executor.run_python(code, data_url, api_key)
        
        assert result.success is True
        assert result.stdout == "hello\n"
        mock_exec.assert_called_once()

@pytest.mark.asyncio
async def test_subprocess_executor_failure():
    executor = SubprocessExecutor()
    code = "exit(1)"
    data_url = "http://test/1"
    api_key = "key"
    
    mock_proc = AsyncMock()
    mock_proc.communicate.return_value = (b"", b"error\n")
    mock_proc.returncode = 1
    
    with patch("asyncio.create_subprocess_exec", return_value=mock_proc):
        result = await executor.run_python(code, data_url, api_key)
        
        assert result.success is False
        assert "Exit code 1" in result.error

@pytest.mark.asyncio
async def test_docker_executor_success():
    with patch("docker.from_env") as mock_docker_env:
        mock_client = MagicMock()
        mock_docker_env.return_value = mock_client
        
        # Mock image check
        mock_client.images.get.return_value = MagicMock()
        
        # Mock container run
        mock_container = MagicMock()
        mock_client.containers.run.return_value = mock_container
        mock_container.wait.return_value = {'StatusCode': 0}
        mock_container.logs.side_effect = [b"output", b""]
        
        executor = DockerExecutor()
        result = await executor.run_python("print(1)", "url", "key")
        
        assert result.success is True
        assert result.stdout == "output"
        mock_client.containers.run.assert_called_once()

@pytest.mark.asyncio
async def test_wrap_code():
    executor = SubprocessExecutor()
    code = "print('test')"
    data_url = "http://data"
    api_key = "secret"
    
    wrapped = executor.wrap_code(code, data_url, api_key)
    
    assert "DATA_URL = \"http://data\"" in wrapped
    assert "API_KEY = \"secret\"" in wrapped
    assert "        print('test')" in wrapped

@pytest.mark.asyncio
async def test_wrap_code_empty():
    executor = SubprocessExecutor()
    wrapped = executor.wrap_code("", "url", "key")
    assert "        pass" in wrapped

K8S_ENV_VARS = (
    "K8S_NAMESPACE",
    "K8S_RUNNER_IMAGE",
    "K8S_IMAGE_PULL_SECRET",
    "K8S_RUNNER_CPU_REQUEST",
    "K8S_RUNNER_CPU_LIMIT",
    "K8S_RUNNER_MEMORY_REQUEST",
    "K8S_RUNNER_MEMORY_LIMIT",
    "K8S_RUN_AS_USER",
    "K8S_RUN_AS_GROUP",
    "K8S_FS_GROUP",
)

@pytest.mark.asyncio
async def test_k8s_executor_success(monkeypatch):
    for var in K8S_ENV_VARS:
        monkeypatch.delenv(var, raising=False)

    with patch("kubernetes.config.load_kube_config"), \
         patch("kubernetes.client.CoreV1Api") as mock_api_class:
        
        mock_api = MagicMock()
        mock_api_class.return_value = mock_api
        
        # Mock pod status
        mock_pod_running = MagicMock()
        mock_pod_running.status.phase = "Running"
        mock_pod_succeeded = MagicMock()
        mock_pod_succeeded.status.phase = "Succeeded"
        
        mock_api.read_namespaced_pod.side_effect = [mock_pod_running, mock_pod_succeeded]
        mock_api.read_namespaced_pod_log.return_value = "k8s output"
        
        executor = K8sExecutor()
        result = await executor.run_python("print(1)", "url", "key")
        
        assert result.success is True
        assert result.stdout == "k8s output"
        mock_api.create_namespaced_pod.assert_called_once()

        pod = mock_api.create_namespaced_pod.call_args.kwargs["body"]
        assert pod.spec.security_context is None
        assert pod.spec.image_pull_secrets is None

        container = pod.spec.containers[0]
        assert container.image == "python:3.12-slim"
        assert container.resources.requests == {"cpu": "125m", "memory": "128Mi"}
        assert container.resources.limits == {"cpu": "500m", "memory": "128Mi"}
        assert container.security_context.run_as_non_root is True
        assert container.security_context.run_as_user is None
        assert container.security_context.run_as_group is None
        assert container.security_context.allow_privilege_escalation is False

@pytest.mark.asyncio
async def test_k8s_executor_env_overrides(monkeypatch):
    monkeypatch.setenv("K8S_RUNNER_IMAGE", "registry.internal/python:3.12-slim")
    monkeypatch.setenv("K8S_IMAGE_PULL_SECRET", "regcred")
    monkeypatch.setenv("K8S_RUNNER_CPU_REQUEST", "250m")
    monkeypatch.setenv("K8S_RUNNER_CPU_LIMIT", "1000m")
    monkeypatch.setenv("K8S_RUNNER_MEMORY_REQUEST", "256Mi")
    monkeypatch.setenv("K8S_RUNNER_MEMORY_LIMIT", "256Mi")
    monkeypatch.setenv("K8S_RUN_AS_USER", "1000")
    monkeypatch.setenv("K8S_RUN_AS_GROUP", "1000")
    monkeypatch.setenv("K8S_FS_GROUP", "1000")

    with patch("kubernetes.config.load_kube_config"), \
         patch("kubernetes.client.CoreV1Api") as mock_api_class:

        mock_api = MagicMock()
        mock_api_class.return_value = mock_api

        mock_pod_succeeded = MagicMock()
        mock_pod_succeeded.status.phase = "Succeeded"
        mock_api.read_namespaced_pod.return_value = mock_pod_succeeded
        mock_api.read_namespaced_pod_log.return_value = "ok"

        executor = K8sExecutor()
        result = await executor.run_python("print(1)", "url", "key")

        assert result.success is True
        pod = mock_api.create_namespaced_pod.call_args.kwargs["body"]
        assert pod.spec.security_context.run_as_non_root is True
        assert pod.spec.security_context.run_as_user == 1000
        assert pod.spec.security_context.run_as_group == 1000
        assert pod.spec.security_context.fs_group == 1000
        assert [s.name for s in pod.spec.image_pull_secrets] == ["regcred"]

        container = pod.spec.containers[0]
        assert container.image == "registry.internal/python:3.12-slim"
        assert container.resources.requests == {"cpu": "250m", "memory": "256Mi"}
        assert container.resources.limits == {"cpu": "1000m", "memory": "256Mi"}
        assert container.security_context.run_as_user == 1000
        assert container.security_context.run_as_group == 1000

@pytest.mark.asyncio
async def test_k8s_executor_whitespace_and_partial_fs_group(monkeypatch):
    for var in K8S_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("K8S_RUNNER_IMAGE", "   ")
    monkeypatch.setenv("K8S_RUN_AS_USER", "   ")
    monkeypatch.setenv("K8S_FS_GROUP", "2000")

    with patch("kubernetes.config.load_kube_config"), \
         patch("kubernetes.client.CoreV1Api") as mock_api_class:

        mock_api = MagicMock()
        mock_api_class.return_value = mock_api
        mock_pod_succeeded = MagicMock()
        mock_pod_succeeded.status.phase = "Succeeded"
        mock_api.read_namespaced_pod.return_value = mock_pod_succeeded
        mock_api.read_namespaced_pod_log.return_value = "ok"

        executor = K8sExecutor()
        result = await executor.run_python("print(1)", "url", "key")

        assert result.success is True
        pod = mock_api.create_namespaced_pod.call_args.kwargs["body"]
        assert pod.spec.security_context.fs_group == 2000
        assert pod.spec.security_context.run_as_user is None
        assert pod.spec.containers[0].image == "python:3.12-slim"
        assert pod.spec.containers[0].security_context.run_as_user is None

@pytest.mark.parametrize("bad_value", ["not-an-int", "-1"])
def test_k8s_executor_invalid_uid_env_raises(monkeypatch, bad_value):
    for var in K8S_ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("K8S_RUN_AS_USER", bad_value)

    with patch("kubernetes.config.load_kube_config"), \
         patch("kubernetes.client.CoreV1Api"):
        with pytest.raises(ValueError, match="K8S_RUN_AS_USER"):
            K8sExecutor()

@pytest.mark.asyncio
async def test_docker_executor_failure():
    with patch("docker.from_env") as mock_docker_env:
        mock_client = MagicMock()
        mock_docker_env.return_value = mock_client
        mock_client.images.get.return_value = MagicMock()
        
        mock_container = MagicMock()
        mock_client.containers.run.return_value = mock_container
        mock_container.wait.return_value = {'StatusCode': 1}
        mock_container.logs.side_effect = [b"", b"error"]
        
        # Mock network detection
        mock_this = MagicMock()
        mock_this.attrs = {'NetworkSettings': {'Networks': {'bridge': {}}}}
        mock_client.containers.get.return_value = mock_this
        
        executor = DockerExecutor()
        result = await executor.run_python("print(1)", "url", "key")
        
        assert result.success is False
        assert "Container exited with 1" in result.error
