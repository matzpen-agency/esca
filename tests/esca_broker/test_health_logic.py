import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock
import uuid
from broker_app.main import app
from broker_app.api.deps import get_db, get_redis, get_mongo, get_s3
from esca_core.models import User
from broker_app.api.auth import get_current_user

@pytest_asyncio.fixture
async def client(mock_db_session):
    # Setup base dependencies
    app.dependency_overrides[get_db] = lambda: mock_db_session
    app.dependency_overrides[get_current_user] = lambda: User(id=uuid.uuid4(), is_admin=True, email='admin@esca.test')
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    
    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_health_ping_only_enabled_services(client, mock_redis, mock_mongo, mock_s3, mock_db_session):
    """
    Verifies that the health endpoint only calls .ping() on services that are actually enabled (not None).
    """
    # 1. Setup: Enable Redis, but disable Mongo and S3
    app.dependency_overrides[get_redis] = lambda: mock_redis
    app.dependency_overrides[get_mongo] = lambda: None
    app.dependency_overrides[get_s3] = lambda: None
    
    # Reset mocks to ensure clean state
    mock_redis.ping.reset_mock()
    mock_mongo.ping.reset_mock()
    mock_s3.ping.reset_mock()
    
    # 2. Execute
    response = await client.get("/mgmt/health")
    
    # 3. Assert
    assert response.status_code == 200
    data = response.json()
    
    assert data["redis"] == "up"
    assert data["mongo"] == "disabled"
    assert data["s3"] == "disabled"
    assert data["postgres"] == "up"
    assert data["status"] == "healthy"
    
    # Verify ping calls
    mock_redis.ping.assert_called_once()
    mock_mongo.ping.assert_not_called()
    mock_s3.ping.assert_not_called()

@pytest.mark.asyncio
async def test_health_all_disabled_is_healthy(client):
    """
    Verifies that if all services are disabled, the system is considered healthy (minimal state).
    """
    app.dependency_overrides[get_redis] = lambda: None
    app.dependency_overrides[get_mongo] = lambda: None
    app.dependency_overrides[get_s3] = lambda: None
    
    response = await client.get("/mgmt/health")
    assert response.status_code == 200
    data = response.json()
    
    assert data["redis"] == "disabled"
    assert data["mongo"] == "disabled"
    assert data["s3"] == "disabled"
    assert data["status"] == "healthy"

@pytest.mark.asyncio
async def test_health_down_reporting_with_error(client, mock_redis, mock_db_session):
    """
    Verifies that if a service ping fails, it reports 'down' and includes the error if available.
    """
    app.dependency_overrides[get_redis] = lambda: mock_redis
    app.dependency_overrides[get_mongo] = lambda: None
    app.dependency_overrides[get_s3] = lambda: None
    
    # Mock a connection error
    mock_redis.ping.side_effect = Exception("Connection Refused")
    
    response = await client.get("/mgmt/health")
    assert response.status_code == 200
    data = response.json()
    
    assert data["redis"] == "down"
    assert data["redis_error"] == "Connection Refused"
    assert data["status"] == "degraded"
