"""HTTP surface of the tier-independent operations: typed errors, bounds and lineage."""
import json
import uuid
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from broker_app.api.auth import get_current_api_key
from broker_app.api.deps import get_db, get_mongo, get_redis, get_s3
from broker_app.main import app
from esca_core.models import ApiKey, EscaPointer, Project

PROJECT_ID = uuid.uuid4()
ORDERS = [{"id": f"o-{i}", "total": i} for i in range(100)]


@pytest_asyncio.fixture
async def client(mock_db_session, mock_redis, mock_mongo, mock_s3):
    app.dependency_overrides[get_db] = lambda: mock_db_session
    app.dependency_overrides[get_redis] = lambda: mock_redis
    app.dependency_overrides[get_mongo] = lambda: mock_mongo
    app.dependency_overrides[get_s3] = lambda: mock_s3
    app.dependency_overrides[get_current_api_key] = lambda: ApiKey(id=uuid.uuid4(), project_id=PROJECT_ID, key_hash="h", is_active=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


def _stored(mock_db_session, mock_redis, body: bytes, content_type="application/json", **pointer_fields):
    pointer = EscaPointer(esca_id=uuid.uuid4(), project_id=PROJECT_ID, tier="redis", physical_location="k", content_type=content_type, **pointer_fields)
    project = Project(id=PROJECT_ID, name="p", quota_bytes=10_000_000)
    result = MagicMock()
    result.scalar_one_or_none.side_effect = [pointer, project]
    mock_db_session.execute.return_value = result
    mock_redis.get_payload.return_value = body
    return pointer


@pytest.mark.asyncio
async def test_describe_select_peek_find_sql(client, mock_db_session, mock_redis):
    body = json.dumps({"orders": ORDERS}).encode()
    for method, route, payload, check in [
        ("get", "describe", None, lambda r: r["record_count"] == 100 and r["records_path"] == "$.orders"),
        ("post", "select", {"path": "$.orders[1].id"}, lambda r: r == {"value": "o-1"}),
        ("post", "peek", {"path": "$.orders", "limit": 2}, lambda r: r["items"][1]["id"] == "o-1" and r["next_cursor"] == 2),
        ("post", "find", {"pattern": "^o-9\\d$"}, lambda r: r["total_matches"] == 10),
        ("post", "sql", {"sql": "SELECT sum(total) FROM data"}, lambda r: r["rows"] == [[4950]]),
    ]:
        pointer = _stored(mock_db_session, mock_redis, body)
        response = await getattr(client, method)(f"/storage/{pointer.esca_id}/{route}", **({"json": payload} if payload else {}))
        assert response.status_code == 200, (route, response.text)
        assert check(response.json()), route


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "route, payload, status, code",
    [
        ("select", {"path": "$.nope"}, 422, "PATH_NO_MATCH"),
        ("select", {"path": "$..id"}, 400, "INVALID_PATH"),
        ("select", {"path": "$.orders", "max_bytes": 100}, 413, "RESULT_TOO_LARGE"),
        ("sql", {"sql": "SELECT * FROM read_text('/etc/passwd')"}, 400, "INVALID_SQL"),
        ("derive", {"op": "jmespath", "expression": "orders[?"}, 400, "INVALID_EXPRESSION"),
    ],
)
async def test_errors_are_typed(client, mock_db_session, mock_redis, route, payload, status, code):
    pointer = _stored(mock_db_session, mock_redis, json.dumps({"orders": ORDERS}).encode())
    response = await client.post(f"/storage/{pointer.esca_id}/{route}", json=payload)
    assert response.status_code == status
    assert response.json()["detail"]["code"] == code


@pytest.mark.asyncio
async def test_unknown_request_fields_are_rejected(client, mock_db_session, mock_redis):
    pointer = _stored(mock_db_session, mock_redis, b"[]")
    response = await client.post(f"/storage/{pointer.esca_id}/peek", json={"limit": 2, "evil": True})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_derive_creates_a_child_pointer_and_leaves_the_parent(client, mock_db_session, mock_redis):
    expires = datetime(2030, 1, 1)
    parent = _stored(mock_db_session, mock_redis, json.dumps(ORDERS).encode(), expires_at=expires, meta={"tool_name": "list_orders"})

    response = await client.post(f"/storage/{parent.esca_id}/derive", json={"op": "sql", "expression": "SELECT id FROM data WHERE total > 97"})

    assert response.status_code == 200
    body = response.json()
    child = mock_db_session.add.call_args.args[0]
    assert child.parent_id == parent.esca_id and str(child.esca_id) == body["esca_id"]
    assert child.expires_at == expires
    assert child.meta["tool_name"] == "list_orders" and child.meta["derived_by"] == "sql"
    stored_bytes = mock_redis.set_payload.call_args.args[1]
    assert json.loads(stored_bytes) == [{"id": "o-98"}, {"id": "o-99"}]
    assert mock_redis.set_payload.call_args.args[0] != "k"  # parent's payload untouched


@pytest.mark.asyncio
async def test_expired_pointer_is_gone(client, mock_db_session, mock_redis):
    pointer = _stored(mock_db_session, mock_redis, b"[]", expires_at=datetime.utcnow() - timedelta(seconds=1))
    response = await client.get(f"/storage/{pointer.esca_id}/describe")
    assert response.status_code == 410
