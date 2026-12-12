import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch
import uuid
import json
from broker_app.main import app
from broker_app.api.deps import get_db, get_redis, get_mongo, get_s3
from esca_core.models import Project, ApiKey, EscaPointer, User
from broker_app.api.auth import get_current_user

@pytest_asyncio.fixture
async def client(mock_db_session, mock_redis, mock_mongo, mock_s3):
    app.dependency_overrides[get_db] = lambda: mock_db_session
    app.dependency_overrides[get_redis] = lambda: mock_redis
    app.dependency_overrides[get_mongo] = lambda: mock_mongo
    app.dependency_overrides[get_s3] = lambda: mock_s3
    app.dependency_overrides[get_current_user] = lambda: User(id=uuid.uuid4(), is_admin=True, email='test@test.com', name='Test')
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    
    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_list_projects(client, mock_db_session):
    projects = [Project(id=uuid.uuid4(), name="P1"), Project(id=uuid.uuid4(), name="P2")]
    mock_result = MagicMock()
    mock_result.all.return_value = [(projects[0], 0), (projects[1], 0)]
    mock_db_session.execute.return_value = mock_result
    
    response = await client.get("/mgmt/projects")
    assert response.status_code == 200
    assert len(response.json()) == 2
    assert response.json()[0]["name"] == "P1"

@pytest.mark.asyncio
async def test_create_project_success(client, mock_db_session):
    payload = {"name": "New Project", "quota_bytes": 1000}
    
    # Mock refresh to set ID
    async def mock_refresh(obj):
        obj.id = uuid.uuid4()
    mock_db_session.refresh.side_effect = mock_refresh
    
    response = await client.post("/mgmt/projects", json=payload)
    assert response.status_code == 200
    assert response.json()["name"] == "New Project"
    assert mock_db_session.add.call_count == 2
    mock_db_session.commit.assert_called_once()

@pytest.mark.asyncio
async def test_update_project(client, mock_db_session):
    project_id = uuid.uuid4()
    project = Project(id=project_id, name="Old Name")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = project
    mock_db_session.execute.return_value = mock_result
    
    response = await client.patch(f"/mgmt/projects/{project_id}", json={"name": "New Name"})
    assert response.status_code == 200
    assert project.name == "New Name"

@pytest.mark.asyncio
async def test_delete_project(client, mock_db_session, mock_redis):
    project_id = uuid.uuid4()
    project = Project(id=project_id, name="To Delete")
    pointer = EscaPointer(esca_id=uuid.uuid4(), project_id=project_id, tier="redis", physical_location="loc")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = project
    mock_result.scalars.return_value.all.return_value = [pointer]
    mock_db_session.execute.return_value = mock_result
    
    response = await client.delete(f"/mgmt/projects/{project_id}")
    assert response.status_code == 200
    mock_redis.delete_payload.assert_called_once_with("loc")
    # Bulk deletes
    assert mock_db_session.execute.call_count >= 3 

@pytest.mark.asyncio
async def test_delete_project_multi_tier(client, mock_db_session, mock_redis, mock_mongo, mock_s3):
    project_id = uuid.uuid4()
    project = Project(id=project_id, name="To Delete")
    p1 = EscaPointer(esca_id=uuid.uuid4(), project_id=project_id, tier="redis", physical_location="r1")
    p2 = EscaPointer(esca_id=uuid.uuid4(), project_id=project_id, tier="mongo", physical_location="m1")
    p3 = EscaPointer(esca_id=uuid.uuid4(), project_id=project_id, tier="s3", physical_location="s1")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = project
    mock_result.scalars.return_value.all.return_value = [p1, p2, p3]
    mock_db_session.execute.return_value = mock_result
    
    response = await client.delete(f"/mgmt/projects/{project_id}")
    assert response.status_code == 200
    mock_redis.delete_payload.assert_called_once_with("r1")
    mock_mongo.delete_payload.assert_called_once_with("m1")
    mock_s3.delete_payload.assert_called_once_with("s1")

@pytest.mark.asyncio
async def test_get_stats(client, mock_db_session):
    # Mock counts and distribution
    mock_result = MagicMock()
    # 1. total_projects, 2. total_keys, 3. tier_distribution, 4. projects_by_usage
    mock_result.scalar.side_effect = [10, 5]
    mock_result.all.side_effect = [
        [("redis", 100), ("mongo", 200)], # Distribution
        [(uuid.uuid4(), "P1", 300)]        # Usage
    ]
    mock_db_session.execute.return_value = mock_result
    
    response = await client.get("/mgmt/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["total_projects"] == 10
    assert data["tier_distribution"]["redis"] == 100
    assert data["projects_by_usage"][0]["storage_bytes"] == 300

@pytest.mark.asyncio
async def test_health_check(client, mock_redis, mock_mongo, mock_s3):
    mock_redis.ping.return_value = True
    mock_mongo.ping.return_value = True
    mock_s3.ping.return_value = True
    
    response = await client.get("/mgmt/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["redis"] == "up"
    assert data["mongo"] == "up"
    assert data["s3"] == "up"
    assert data["postgres"] == "up"

@pytest.mark.asyncio
async def test_health_check_degraded(client, mock_redis, mock_mongo, mock_s3, mock_db_session):
    mock_redis.ping.return_value = True
    mock_mongo.ping.return_value = False
    mock_s3.ping.return_value = True
    mock_db_session.execute.side_effect = Exception("DB Down")
    
    response = await client.get("/mgmt/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "degraded"
    assert data["postgres"] == "down"
    assert data["mongo"] == "down"
    assert data["redis"] == "up"

@pytest.mark.asyncio
async def test_cleanup_expired_data_multi_tier(client, mock_db_session, mock_redis, mock_mongo):
    project = Project(id=uuid.uuid4(), retention_hours=24)
    p1 = EscaPointer(esca_id=uuid.uuid4(), project_id=project.id, tier="redis", physical_location="r1")
    p2 = EscaPointer(esca_id=uuid.uuid4(), project_id=project.id, tier="mongo", physical_location="m1")
    
    mock_result = MagicMock()
    # projects with retention, their old pointers, pointers past their TTL
    mock_result.scalars.return_value.all.side_effect = [[project], [p1, p2], []]
    mock_db_session.execute.return_value = mock_result

    response = await client.post("/mgmt/cleanup")
    assert response.json()["cleaned_count"] == 2
    mock_redis.delete_payload.assert_called_once_with("r1")
    mock_mongo.delete_payload.assert_called_once_with("m1")

@pytest.mark.asyncio
async def test_cleanup_purges_ttl_expired_pointers_once(client, mock_db_session, mock_redis):
    project = Project(id=uuid.uuid4(), retention_hours=24)
    by_retention = EscaPointer(esca_id=uuid.uuid4(), project_id=project.id, tier="redis", physical_location="r1")
    by_ttl = EscaPointer(esca_id=uuid.uuid4(), project_id=uuid.uuid4(), tier="redis", physical_location="r2")

    mock_result = MagicMock()
    # by_retention is also past its TTL; it must be deleted once.
    mock_result.scalars.return_value.all.side_effect = [[project], [by_retention], [by_retention, by_ttl]]
    mock_db_session.execute.return_value = mock_result

    response = await client.post("/mgmt/cleanup")
    assert response.json()["cleaned_count"] == 2
    assert sorted(c.args[0] for c in mock_redis.delete_payload.call_args_list) == ["r1", "r2"]

@pytest.mark.asyncio
async def test_update_project_not_found(client, mock_db_session):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    response = await client.patch(f"/mgmt/projects/{uuid.uuid4()}", json={"name": "N"})
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_delete_project_not_found(client, mock_db_session):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    response = await client.delete(f"/mgmt/projects/{uuid.uuid4()}")
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_api_key_lifecycle(client, mock_db_session):
    project_id = uuid.uuid4()
    mock_project = Project(id=project_id)
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_project
    mock_db_session.execute.return_value = mock_result
    
    # 1. Create Key
    response = await client.post(f"/mgmt/keys?project_id={project_id}", json={"project_id": str(project_id), "label": "K1"})
    assert response.status_code == 200
    assert "raw_key" in response.json()
    key_id = response.json()["id"]
    
    # 2. List Keys
    keys = [ApiKey(id=uuid.uuid4(), label="K1", key_hash="h", project_id=project_id)]
    mock_result.scalars.return_value.all.return_value = keys
    response = await client.get(f"/mgmt/keys?project_id={project_id}")
    assert response.status_code == 200
    assert len(response.json()) == 1
    
    # 3. Delete Key
    mock_result.scalar_one_or_none.return_value = keys[0]
    response = await client.delete(f"/mgmt/keys/{keys[0].id}")
    assert response.status_code == 200
    mock_db_session.delete.assert_called_once()

@pytest.mark.asyncio
async def test_health_check_disabled_tiers(client, mock_db_session):
    # Disable mongo and s3, leave redis enabled
    app.dependency_overrides[get_mongo] = lambda: None
    app.dependency_overrides[get_s3] = lambda: None
    
    # Let's mock the redis ping
    mock_redis = MagicMock()
    mock_redis.ping = AsyncMock(return_value=True)
    app.dependency_overrides[get_redis] = lambda: mock_redis
    
    mock_db_session.execute = AsyncMock() # mock postgres up
    
    response = await client.get("/mgmt/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["mongo"] == "disabled"
    assert data["s3"] == "disabled"
    assert data["redis"] == "up"
    assert data["postgres"] == "up"
    # Should be healthy because all enabled components are up
    assert data["status"] == "healthy"
    
    app.dependency_overrides.pop(get_redis, None)
    app.dependency_overrides.pop(get_mongo, None)
    app.dependency_overrides.pop(get_s3, None)
