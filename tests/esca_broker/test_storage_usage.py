import pytest
import uuid
from httpx import AsyncClient, ASGITransport
from unittest.mock import MagicMock
from broker_app.main import app
from broker_app.api.deps import get_db
from broker_app.api.auth import get_current_user
from esca_core.models import Project, User, ProjectRole

@pytest.mark.asyncio
async def test_list_projects_storage_aggregation(mock_db_session):
    # Setup mock user (Admin)
    admin_user = User(id=uuid.uuid4(), is_admin=True, email='admin@test.com', name='Admin')
    app.dependency_overrides[get_current_user] = lambda: admin_user
    app.dependency_overrides[get_db] = lambda: mock_db_session

    # Mock projects
    p1 = Project(id=uuid.uuid4(), name="Project 1")
    p2 = Project(id=uuid.uuid4(), name="Project 2")
    p3 = Project(id=uuid.uuid4(), name="Project 3 (Empty)")

    # Mock result from DB: (Project, used_bytes)
    # P1 has 100 bytes, P2 has 500 bytes, P3 has 0 bytes (None from SQL SUM)
    mock_result = MagicMock()
    mock_result.all.return_value = [
        (p1, 100),
        (p2, 500),
        (p3, None) 
    ]
    mock_db_session.execute.return_value = mock_result

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/mgmt/projects")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 3
    
    # Verify values
    assert data[0]["name"] == "Project 1"
    assert data[0]["used_bytes"] == 100
    assert data[0]["role"] == "manager"
    
    assert data[1]["name"] == "Project 2"
    assert data[1]["used_bytes"] == 500
    
    assert data[2]["name"] == "Project 3 (Empty)"
    assert data[2]["used_bytes"] == 0

    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_list_projects_non_admin_storage(mock_db_session):
    # Setup mock user (Regular User)
    user_id = uuid.uuid4()
    regular_user = User(id=user_id, is_admin=False, email='user@test.com', name='User')
    app.dependency_overrides[get_current_user] = lambda: regular_user
    app.dependency_overrides[get_db] = lambda: mock_db_session

    p1 = Project(id=uuid.uuid4(), name="My Project")

    # Mock result from DB: (Project, used_bytes, role)
    mock_result = MagicMock()
    mock_result.all.return_value = [
        (p1, 1234, ProjectRole.DEVELOPER)
    ]
    mock_db_session.execute.return_value = mock_result

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/mgmt/projects")

    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["name"] == "My Project"
    assert data[0]["used_bytes"] == 1234
    assert data[0]["role"] == "developer"

    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_list_projects_storage_edge_cases(mock_db_session):
    # Setup mock user (Admin)
    admin_user = User(id=uuid.uuid4(), is_admin=True)
    app.dependency_overrides[get_current_user] = lambda: admin_user
    app.dependency_overrides[get_db] = lambda: mock_db_session

    p1 = Project(id=uuid.uuid4(), name="Edge Case Project")

    # Mock result: Large bytes and negative (though negative shouldn't happen in reality)
    # Also test exactly 0
    mock_result = MagicMock()
    mock_result.all.return_value = [
        (p1, 1024 * 1024 * 1024 * 5), # 5GB
    ]
    mock_db_session.execute.return_value = mock_result

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/mgmt/projects")

    assert response.status_code == 200
    data = response.json()
    assert data[0]["used_bytes"] == 5368709120

    app.dependency_overrides.clear()
