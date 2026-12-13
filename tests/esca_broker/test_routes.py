import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock, patch
import uuid
from datetime import datetime, timedelta, timezone
import json
from broker_app.main import app
from broker_app.api.deps import get_db, get_redis, get_mongo, get_s3
from broker_app.api.auth import Principal, get_current_api_key, get_current_principal, get_optional_principal
from esca_core.models import ApiKey, EscaPointer, Project, User
from broker_app.api.auth import get_current_user

# Test data
TEST_API_KEY = "test_key_123"
TEST_PROJECT_ID = uuid.uuid4()

@pytest.fixture
def mock_api_key():
    return ApiKey(id=uuid.uuid4(), project_id=TEST_PROJECT_ID, key_hash="hash", is_active=True)

@pytest.fixture
def mock_project():
    return Project(id=TEST_PROJECT_ID, name="Test Project", quota_bytes=10_000_000)

@pytest_asyncio.fixture
async def client(mock_db_session, mock_redis, mock_mongo, mock_s3, mock_api_key):
    # Dependency overrides
    app.dependency_overrides[get_db] = lambda: mock_db_session
    app.dependency_overrides[get_redis] = lambda: mock_redis
    app.dependency_overrides[get_mongo] = lambda: mock_mongo
    app.dependency_overrides[get_s3] = lambda: mock_s3
    app.dependency_overrides[get_current_api_key] = lambda: mock_api_key
    principal = Principal(project_id=mock_api_key.project_id, api_key_id=mock_api_key.id)
    app.dependency_overrides[get_current_principal] = lambda: principal
    app.dependency_overrides[get_optional_principal] = lambda: principal
    app.dependency_overrides[get_current_user] = lambda: User(id=uuid.uuid4(), is_admin=True, email='test@test.com', name='Test')
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    
    app.dependency_overrides.clear()

@pytest.mark.asyncio
async def test_save_data_redis(client, mock_db_session, mock_redis, mock_project):
    # Mock project lookup
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_project
    mock_db_session.execute.return_value = mock_result
    
    payload = b"small payload"
    response = await client.post("/storage/save", content=payload)
    
    assert response.status_code == 200
    data = response.json()
    assert "esca_id" in data
    assert data["tier"] == "redis"
    mock_redis.set_payload.assert_called_once()
    mock_db_session.add.assert_called_once()
    mock_db_session.commit.assert_called_once()

@pytest.mark.asyncio
async def test_get_data_success(client, mock_db_session, mock_redis):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(
        esca_id=esca_id,
        project_id=TEST_PROJECT_ID,
        tier="redis",
        physical_location=str(esca_id),
        size_bytes=100
    )
    
    # Mock pointer lookup
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    
    mock_redis.get_payload.return_value = b"some data"
    
    response = await client.get(f"/storage/{esca_id}")
    
    assert response.status_code == 200
    assert response.content == b"some data"

@pytest.mark.asyncio
async def test_get_data_not_found(client, mock_db_session):
    esca_id = uuid.uuid4()
    
    # Mock pointer lookup returning None
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    
    response = await client.get(f"/storage/{esca_id}")
    
    assert response.status_code == 404
    assert response.json()["detail"] == "Pointer not found"

@pytest.mark.asyncio
async def test_validate_data_success(client, mock_db_session, mock_redis):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(
        esca_id=esca_id,
        project_id=TEST_PROJECT_ID,
        tier="redis",
        physical_location=str(esca_id),
        size_bytes=100
    )
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    
    mock_redis.get_payload.return_value = json.dumps({"name": "test"}).encode()
    
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"]
    }
    
    response = await client.post(f"/storage/{esca_id}/validate", json={"schema": schema})
    
    assert response.status_code == 200
    assert response.json()["valid"] is True

@pytest.mark.asyncio
async def test_validate_data_failure(client, mock_db_session, mock_redis):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(
        esca_id=esca_id,
        project_id=TEST_PROJECT_ID,
        tier="redis",
        physical_location=str(esca_id),
        size_bytes=100
    )
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    
    mock_redis.get_payload.return_value = json.dumps({"name": 123}).encode() # Invalid type
    
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"]
    }
    
    response = await client.post(f"/storage/{esca_id}/validate", json={"schema": schema})
    
    assert response.status_code == 200
    assert response.json()["valid"] is False
    assert "error" in response.json()

@pytest.mark.asyncio
async def test_to_markdown_success(client, mock_db_session, mock_mongo):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(
        esca_id=esca_id,
        project_id=TEST_PROJECT_ID,
        tier="mongo",
        physical_location=str(esca_id),
        size_bytes=100
    )
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    
    mock_mongo.get_payload.return_value = json.dumps([{"a": 1, "b": 2}]).encode()
    
    response = await client.post(f"/storage/{esca_id}/markdown", json={"fields": ["a"]})
    
    assert response.status_code == 200
    assert "markdown" in response.json()
    assert "| a |" in response.json()["markdown"]

@pytest.mark.asyncio
async def test_save_data_mongo(client, mock_db_session, mock_mongo, mock_project):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_project
    mock_db_session.execute.return_value = mock_result
    
    # Mongo tier is for > 1MB and <= 50MB
    payload = b"large" * 250000 # 1,250,000 bytes (> 1MB)
    response = await client.post("/storage/save", content=payload)
    
    assert response.status_code == 200
    assert response.json()["tier"] == "mongo"
    mock_mongo.set_payload.assert_called_once()

@pytest.mark.asyncio
async def test_save_data_s3(client, mock_db_session, mock_s3, mock_project):
    # Increase quota for S3 test
    mock_project.quota_bytes = 100_000_000
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_project
    mock_db_session.execute.return_value = mock_result
    
    # S3 tier is for > 50MB
    payload = b"huge" * 15_000_000 # 60,000,000 bytes (> 50MB)
    response = await client.post("/storage/save", content=payload)
    
    assert response.status_code == 200
    assert response.json()["tier"] == "s3"
    mock_s3.set_payload.assert_called_once()

@pytest.mark.asyncio
async def test_list_pointers(client, mock_db_session):
    pointers = [EscaPointer(esca_id=uuid.uuid4(), project_id=TEST_PROJECT_ID, tier="redis")]
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = pointers
    mock_db_session.execute.return_value = mock_result
    
    response = await client.get("/mgmt/pointers") # Note: pointers are in mgmt router
    assert response.status_code == 200
    assert len(response.json()) == 1

@pytest.mark.asyncio
async def test_download_pointer(client, mock_db_session, mock_redis):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(esca_id=esca_id, project_id=TEST_PROJECT_ID, tier="redis", physical_location="loc")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    mock_redis.get_payload.return_value = b"data"
    
    response = await client.get(f"/mgmt/pointers/{esca_id}/download")
    assert response.status_code == 200
    assert response.content == b"data"
    assert "attachment" in response.headers["Content-Disposition"]

@pytest.mark.asyncio
async def test_save_data_quota_exceeded(client, mock_db_session, mock_project):
    mock_project.quota_bytes = 10
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_project
    mock_db_session.execute.return_value = mock_result
    
    response = await client.post("/storage/save", content=b"too much data")
    assert response.status_code == 413
    assert "quota" in response.json()["detail"]

@pytest.mark.asyncio
async def test_get_presigned_url_success(client, mock_db_session, mock_s3):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(esca_id=esca_id, project_id=TEST_PROJECT_ID, tier="s3", physical_location="loc")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    mock_s3.generate_presigned_url.return_value = "http://presigned"
    
    response = await client.get(f"/storage/{esca_id}/url")
    assert response.status_code == 200
    assert response.json()["url"] == "http://presigned"

@pytest.mark.asyncio
async def test_query_data_success(client, mock_db_session, mock_s3):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(esca_id=esca_id, project_id=TEST_PROJECT_ID, tier="s3", physical_location="loc")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    mock_s3.query_sql.return_value = [{"col": 1}]
    
    response = await client.post(f"/storage/{esca_id}/query", json={"sql": "SELECT *"})
    assert response.status_code == 200
    assert response.json()["result"] == [{"col": 1}]

@pytest.mark.asyncio
async def test_patch_data_success(client, mock_db_session, mock_mongo):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(esca_id=esca_id, project_id=TEST_PROJECT_ID, tier="mongo", physical_location="loc")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    
    response = await client.post(f"/storage/{esca_id}/patch", json={"patch": {"": {"a": 1}}})
    assert response.status_code == 200
    mock_mongo.patch_document.assert_called_once()

@pytest.mark.asyncio
async def test_aggregate_data_success(client, mock_db_session, mock_mongo):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(esca_id=esca_id, project_id=TEST_PROJECT_ID, tier="mongo", physical_location="loc")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    mock_mongo.aggregate.return_value = [{"res": 1}]
    
    response = await client.post(f"/storage/{esca_id}/aggregate", json={"pipeline": []})
    assert response.status_code == 200
    assert response.json()["result"] == [{"res": 1}]

@pytest.mark.asyncio
async def test_diff_docs_success(client, mock_db_session, mock_mongo):
    id1 = uuid.uuid4()
    id2 = uuid.uuid4()
    pointer1 = EscaPointer(esca_id=id1, project_id=TEST_PROJECT_ID, tier="mongo", physical_location="loc1")
    pointer2 = EscaPointer(esca_id=id2, project_id=TEST_PROJECT_ID, tier="mongo", physical_location="loc2")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.side_effect = [pointer1, pointer2]
    mock_db_session.execute.return_value = mock_result
    
    mock_mongo.get_payload.side_effect = [b'{"a": 1}', b'{"a": 2}']
    
    response = await client.post(f"/storage/{id1}/diff", json={"other_id": str(id2)})
    assert response.status_code == 200
    assert "diff" in response.json()

@pytest.mark.asyncio
async def test_diff_docs_cross_tier(client, mock_db_session, mock_redis, mock_mongo):
    id1 = uuid.uuid4()
    id2 = uuid.uuid4()
    # One in Redis, one in Mongo
    pointer1 = EscaPointer(esca_id=id1, project_id=TEST_PROJECT_ID, tier="redis", physical_location="loc1")
    pointer2 = EscaPointer(esca_id=id2, project_id=TEST_PROJECT_ID, tier="mongo", physical_location="loc2")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.side_effect = [pointer1, pointer2]
    mock_db_session.execute.return_value = mock_result
    
    mock_redis.get_payload.return_value = b'{"a": 1}'
    mock_mongo.get_payload.return_value = b'{"a": 2}'
    
    response = await client.post(f"/storage/{id1}/diff", json={"other_id": str(id2)})
    assert response.status_code == 200
    data = response.json()
    assert len(data["diff"]) > 0
    assert data["diff"][0]["action"] == "change"

@pytest.mark.asyncio
async def test_diff_docs_invalid_json(client, mock_db_session, mock_redis):
    id1 = uuid.uuid4()
    id2 = uuid.uuid4()
    pointer1 = EscaPointer(esca_id=id1, project_id=TEST_PROJECT_ID, tier="redis", physical_location="loc1")
    pointer2 = EscaPointer(esca_id=id2, project_id=TEST_PROJECT_ID, tier="redis", physical_location="loc2")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.side_effect = [pointer1, pointer2]
    mock_db_session.execute.return_value = mock_result
    
    mock_redis.get_payload.side_effect = [b'{"a": 1}', b'not json']
    
    response = await client.post(f"/storage/{id1}/diff", json={"other_id": str(id2)})
    assert response.status_code == 400
    assert "not valid JSON" in response.json()["detail"]

@pytest.mark.asyncio
async def test_validate_data_not_found(client, mock_db_session):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    response = await client.post(f"/storage/{uuid.uuid4()}/validate", json={"schema": {}})
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_markdown_not_found(client, mock_db_session):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    response = await client.post(f"/storage/{uuid.uuid4()}/markdown", json={})
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_url_not_found(client, mock_db_session):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    response = await client.get(f"/storage/{uuid.uuid4()}/url")
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_query_not_found(client, mock_db_session):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    response = await client.post(f"/storage/{uuid.uuid4()}/query", json={"sql": ""})
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_patch_not_found(client, mock_db_session):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    response = await client.post(f"/storage/{uuid.uuid4()}/patch", json={"patch": {}})
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_aggregate_not_found(client, mock_db_session):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    response = await client.post(f"/storage/{uuid.uuid4()}/aggregate", json={"pipeline": []})
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_get_data_without_api_key_success(client, mock_db_session, mock_redis):
    # Temporarily remove the dependency override for this test
    app.dependency_overrides.pop(get_current_api_key, None)
    
    esca_id = uuid.uuid4()
    pointer = EscaPointer(
        esca_id=esca_id,
        project_id=TEST_PROJECT_ID,
        tier="redis",
        physical_location=str(esca_id),
        size_bytes=100
    )
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    mock_redis.get_payload.return_value = b"shared data"
    
    response = await client.get(f"/storage/{esca_id}")
    
    assert response.status_code == 200
    assert response.content == b"shared data"

@pytest.mark.asyncio
async def test_patch_data_without_api_key_fails(client, mock_db_session, mock_mongo):
    app.dependency_overrides.pop(get_current_api_key, None)
    app.dependency_overrides.pop(get_current_principal, None)
    app.dependency_overrides.pop(get_optional_principal, None)
    
    esca_id = uuid.uuid4()
    response = await client.post(f"/storage/{esca_id}/patch", json={"patch": {"": {"a": 1}}})
    
    # HTTPBearer returns 403 or our dependency returns 401
    assert response.status_code in [401, 403]

@pytest.mark.asyncio
async def test_patch_data_wrong_project_fails(client, mock_db_session, mock_mongo, mock_api_key):
    esca_id = uuid.uuid4()
    # Different project id than the API key's project id
    pointer = EscaPointer(esca_id=esca_id, project_id=uuid.uuid4(), tier="mongo", physical_location="loc")
    
    mock_result = MagicMock()
    # First query might be by API key hash (in get_current_api_key, but it's mocked)
    # The pointer query returns the pointer, but its project_id != api_key.project_id
    # However, our _get_pointer does the check inside the SQL query:
    # stmt = stmt.where(EscaPointer.project_id == api_key.project_id)
    # So if it's the wrong project, it will just return None!
    mock_result.scalar_one_or_none.return_value = None
    mock_db_session.execute.return_value = mock_result
    
    response = await client.post(f"/storage/{esca_id}/patch", json={"patch": {"": {"a": 1}}})
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_copy_data_success(client, mock_db_session, mock_redis, mock_project):
    esca_id = uuid.uuid4()
    pointer = EscaPointer(esca_id=esca_id, project_id=uuid.uuid4(), tier="redis", physical_location="loc", size_bytes=100)
    
    mock_result = MagicMock()
    # _get_pointer returns the pointer (read access)
    # the second query for Project returns mock_project
    mock_result.scalar_one_or_none.side_effect = [pointer, mock_project]
    mock_db_session.execute.return_value = mock_result
    
    mock_redis.get_payload.return_value = b"data to copy"
    
    response = await client.post(f"/storage/{esca_id}/copy")
    assert response.status_code == 200
    assert "esca_id" in response.json()
    assert response.json()["tier"] == "redis"
    mock_redis.set_payload.assert_called_once()
    mock_db_session.add.assert_called_once()
    mock_db_session.commit.assert_called_once()

@pytest.mark.asyncio
async def test_save_data_no_tiers_available(client, mock_db_session, mock_project):
    # Disable all tiers
    app.dependency_overrides[get_redis] = lambda: None
    app.dependency_overrides[get_mongo] = lambda: None
    app.dependency_overrides[get_s3] = lambda: None
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_project
    mock_db_session.execute.return_value = mock_result
    
    payload = b"test payload"
    response = await client.post("/storage/save", content=payload)
    
    assert response.status_code == 500
    assert "No storage tiers available" in response.json()["detail"]
    
    # Restore
    app.dependency_overrides.pop(get_redis, None)
    app.dependency_overrides.pop(get_mongo, None)
    app.dependency_overrides.pop(get_s3, None)

@pytest.mark.asyncio
async def test_patch_data_mongo_disabled(client, mock_db_session):
    # Disable mongo
    app.dependency_overrides[get_mongo] = lambda: None
    
    esca_id = uuid.uuid4()
    pointer = EscaPointer(esca_id=esca_id, project_id=TEST_PROJECT_ID, tier="mongo", physical_location="loc")
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = pointer
    mock_db_session.execute.return_value = mock_result
    
    response = await client.post(f"/storage/{esca_id}/patch", json={"patch": {"": {"a": 1}}})
    
    assert response.status_code == 400
    assert "disabled" in response.json()["detail"].lower()
    
    app.dependency_overrides.pop(get_mongo, None)

@pytest.mark.asyncio
async def test_copy_data_tier_disabled(client, mock_db_session, mock_project, mock_s3):
    # Disable mongo but leave s3 enabled, try copying a mongo pointer
    app.dependency_overrides[get_mongo] = lambda: None
    
    esca_id = uuid.uuid4()
    pointer = EscaPointer(esca_id=esca_id, project_id=uuid.uuid4(), tier="mongo", physical_location="loc", size_bytes=100)
    
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.side_effect = [pointer, mock_project]
    mock_db_session.execute.return_value = mock_result
    
    # Since we need to get original payload to copy, wait... get_payload_from_tier will return None because mongo is disabled
    response = await client.post(f"/storage/{esca_id}/copy")
    
    # physical payload not found
    assert response.status_code == 404
    assert "Original physical payload not found" in response.json()["detail"]
    
    app.dependency_overrides.pop(get_mongo, None)


def _project_lookup(mock_db_session, project):
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = project
    mock_db_session.execute.return_value = mock_result


@pytest.mark.asyncio
async def test_save_records_content_type_ttl_and_meta(client, mock_db_session, mock_project):
    _project_lookup(mock_db_session, mock_project)

    response = await client.post(
        "/storage/save",
        content=b'{"a": 1}',
        headers={"Content-Type": "application/json", "X-Esca-TTL-Seconds": "3600", "X-Esca-Meta": '{"source_tool": "list_orders"}'},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["content_type"] == "application/json"
    assert body["expires_at"].endswith("Z")
    pointer = mock_db_session.add.call_args.args[0]
    assert pointer.content_type == "application/json"
    assert pointer.meta == {"source_tool": "list_orders"}
    assert timedelta(minutes=59) < pointer.expires_at - datetime.now(timezone.utc).replace(tzinfo=None) <= timedelta(hours=1)


@pytest.mark.asyncio
async def test_save_without_headers_keeps_defaults(client, mock_db_session, mock_project):
    _project_lookup(mock_db_session, mock_project)

    response = await client.post("/storage/save", content=b"raw")

    pointer = mock_db_session.add.call_args.args[0]
    assert (pointer.content_type, pointer.expires_at, pointer.meta) == ("application/octet-stream", None, {})
    assert response.json()["expires_at"] is None


@pytest.mark.asyncio
async def test_ttl_is_capped_by_project_retention(client, mock_db_session):
    _project_lookup(mock_db_session, Project(id=TEST_PROJECT_ID, name="P", quota_bytes=10_000, retention_hours=1))

    await client.post("/storage/save", content=b"x", headers={"X-Esca-TTL-Seconds": str(7 * 24 * 3600)})

    pointer = mock_db_session.add.call_args.args[0]
    assert pointer.expires_at - datetime.now(timezone.utc).replace(tzinfo=None) <= timedelta(hours=1)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "headers",
    [{"X-Esca-TTL-Seconds": "0"}, {"X-Esca-TTL-Seconds": "soon"}, {"X-Esca-Meta": "[1]"}, {"X-Esca-Meta": "{bad"}, {"X-Esca-Meta": json.dumps({"k": "v" * 5000})}],
)
async def test_save_rejects_bad_metadata_headers(client, mock_db_session, mock_project, headers):
    _project_lookup(mock_db_session, mock_project)

    response = await client.post("/storage/save", content=b"x", headers=headers)

    assert response.status_code == 400
    mock_db_session.add.assert_not_called()


@pytest.mark.asyncio
async def test_get_returns_stored_content_type(client, mock_db_session, mock_redis):
    pointer = EscaPointer(esca_id=uuid.uuid4(), project_id=TEST_PROJECT_ID, tier="redis", physical_location="k", content_type="text/csv")
    _project_lookup(mock_db_session, pointer)
    mock_redis.get_payload.return_value = b"a,b\n1,2\n"

    response = await client.get(f"/storage/{pointer.esca_id}")

    assert response.headers["content-type"].startswith("text/csv")


@pytest.mark.asyncio
async def test_expired_pointer_is_gone(client, mock_db_session):
    pointer = EscaPointer(
        esca_id=uuid.uuid4(), project_id=TEST_PROJECT_ID, tier="redis", physical_location="k",
        expires_at=datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1),
    )
    _project_lookup(mock_db_session, pointer)

    response = await client.get(f"/storage/{pointer.esca_id}")

    assert response.status_code == 410
