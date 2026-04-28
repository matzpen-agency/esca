import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch
from compute_app.main import app
from compute_app.api.deps import get_esca_client
from compute_app.executor import ExecutionResult
import os

@pytest_asyncio.fixture
async def client():
    # Mock EscaClient
    mock_esca = MagicMock() # Use MagicMock for the container object
    mock_esca.base_url = "http://broker"
    mock_esca.client = MagicMock()
    mock_esca.client.get = AsyncMock(return_value=MagicMock(status_code=200, json=lambda: {"url": "http://signed-url"}))
    mock_esca.save_data = AsyncMock(return_value={"esca_id": "new-id"})
    
    app.dependency_overrides[get_esca_client] = lambda: mock_esca
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    
    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_execute_code_success(client):
    # Mock executor
    mock_result = ExecutionResult(success=True, stdout="output\n", stderr="")
    
    with patch("compute_app.api.routes.SubprocessExecutor") as mock_exec_class:
        mock_exec = AsyncMock()
        mock_exec_class.return_value = mock_exec
        mock_exec.run_python.return_value = mock_result
        
        # Override settings to use SUBPROCESS
        with patch("compute_app.api.routes.settings") as mock_settings:
            mock_settings.COMPUTE_MODE = "SUBPROCESS"
            
            payload = {
                "esca_id": "test-id",
                "code": "print('hello')"
            }
            
            headers = {"Authorization": "Bearer test-token"}
            response = await client.post("/compute/execute", json=payload, headers=headers)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["stdout"] == "output\n"
            assert data["result_esca_id"] == "new-id"

@pytest.mark.asyncio
async def test_execute_code_failure(client):
    # Mock executor failure
    mock_result = ExecutionResult(success=False, stdout="", stderr="error\n", error="some error")
    
    with patch("compute_app.api.routes.SubprocessExecutor") as mock_exec_class:
        mock_exec = AsyncMock()
        mock_exec_class.return_value = mock_exec
        mock_exec.run_python.return_value = mock_result
        
        with patch("compute_app.api.routes.settings") as mock_settings:
            mock_settings.COMPUTE_MODE = "SUBPROCESS"
            
            payload = {
                "esca_id": "test-id",
                "code": "invalid code"
            }
            
            headers = {"Authorization": "Bearer test-token"}
            response = await client.post("/compute/execute", json=payload, headers=headers)
            
            assert response.status_code == 200
            data = response.json()
            assert data["success"] is False
            assert data["error"] == "some error"

@pytest.mark.asyncio
async def test_execute_code_docker_mode(client):
    from compute_app.executor import ExecutionResult
    mock_result = ExecutionResult(success=True, stdout="docker output", stderr="")
    
    with patch("compute_app.api.routes.DockerExecutor") as mock_exec_class:
        mock_exec = AsyncMock()
        mock_exec_class.return_value = mock_exec
        mock_exec.run_python.return_value = mock_result
        
        with patch("compute_app.api.routes.settings") as mock_settings:
            mock_settings.COMPUTE_MODE = "DOCKER"
            
            payload = {"esca_id": "test-id", "code": "print(1)"}
            headers = {"Authorization": "Bearer test-token"}
            response = await client.post("/compute/execute", json=payload, headers=headers)
            
            assert response.status_code == 200
            assert response.json()["stdout"] == "docker output"

@pytest.mark.asyncio
async def test_execute_code_auto_mode_subprocess(client):
    from compute_app.executor import ExecutionResult
    mock_result = ExecutionResult(success=True, stdout="auto output", stderr="")
    
    with patch("compute_app.api.routes.SubprocessExecutor") as mock_exec_class:
        mock_exec = AsyncMock()
        mock_exec_class.return_value = mock_exec
        mock_exec.run_python.return_value = mock_result
        
        with patch("compute_app.api.routes.settings") as mock_settings:
            mock_settings.COMPUTE_MODE = "AUTO"
            mock_settings.E2B_API_KEY = None
            # Targeted mocks for the specific logic we want to test
            with patch("compute_app.api.routes.os.getenv", return_value=None):
                with patch("compute_app.api.routes.os.path.exists", return_value=False):
                    payload = {"esca_id": "test-id", "code": "print(1)"}
                    headers = {"Authorization": "Bearer test-token"}
                    response = await client.post("/compute/execute", json=payload, headers=headers)
                    
                    assert response.status_code == 200
                    assert response.json()["stdout"] == "auto output"
