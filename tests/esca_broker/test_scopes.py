"""
Caller scopes: a scoped token sees only its own scope's pointers, a scoped pointer is
hidden from everyone else (reported as not found), and data created from scoped data
stays in that scope.
"""
import hashlib
import json
import uuid
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient

from broker_app.api import auth
from broker_app.api.auth import Principal, get_current_api_key, get_optional_principal, may_access
from broker_app.api.deps import get_db, get_mongo, get_redis, get_s3
from broker_app.api.logic import commit_or_discard
from broker_app.main import app
from esca_core.models import ApiKey, EscaPointer, Project, ScopedToken

PROJECT = uuid.uuid4()
OTHER_PROJECT = uuid.uuid4()
ALICE = Principal(project_id=PROJECT, scope="caller:alice", api_key_id=uuid.uuid4(), token_id=uuid.uuid4())
BOB = Principal(project_id=PROJECT, scope="caller:bob", api_key_id=uuid.uuid4(), token_id=uuid.uuid4())
PROJECT_KEY = Principal(project_id=PROJECT, api_key_id=uuid.uuid4())
OTHER_PROJECT_KEY = Principal(project_id=OTHER_PROJECT, api_key_id=uuid.uuid4())


def _pointer(scope=None, project=PROJECT, **fields) -> EscaPointer:
    return EscaPointer(esca_id=uuid.uuid4(), project_id=project, tier="redis", physical_location="k",
                       content_type="application/json", scope=scope, **fields)


@pytest.mark.parametrize(
    ("pointer_scope", "principal", "allowed"),
    [
        ("caller:alice", ALICE, True),
        ("caller:alice", BOB, False),  # another caller
        ("caller:alice", PROJECT_KEY, True),  # the owning project's key administers its scopes
        ("caller:alice", OTHER_PROJECT_KEY, False),
        ("caller:alice", None, False),  # anonymous
        (None, ALICE, False),  # a scoped token never sees unscoped (project-wide) data
        (None, PROJECT_KEY, True),
        (None, None, True),  # unscoped pointers keep their original, open-by-id reads
    ],
)
def test_access_rule(pointer_scope, principal, allowed):
    assert may_access(_pointer(pointer_scope), principal) is allowed


def test_a_scoped_token_of_another_project_sees_nothing():
    stranger = Principal(project_id=OTHER_PROJECT, scope="caller:alice")
    assert not may_access(_pointer("caller:alice"), stranger)


# ── Credentials ────────────────────────────────────────────────────────────────

def _db_returning(value):
    db = MagicMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = value

    async def execute(stmt):
        db.statements.append(stmt)
        return result

    db.statements = []
    db.execute = execute
    return db


@pytest.mark.asyncio
async def test_a_live_scoped_token_authenticates_as_its_scope():
    token = ScopedToken(project_id=PROJECT, api_key_id=uuid.uuid4(), scope="caller:alice", token_hash="h",
                        expires_at=datetime.utcnow() + timedelta(hours=1))
    db = _db_returning(token)
    principal = await get_optional_principal(HTTPAuthorizationCredentials(scheme="Bearer", credentials="esct_abc"), db)
    assert principal == Principal(project_id=PROJECT, scope="caller:alice", api_key_id=token.api_key_id, token_id=token.id)
    # The lookup itself excludes revoked and expired tokens and tokens of inactive keys.
    sql = str(db.statements[0].compile(compile_kwargs={"literal_binds": False}))
    assert "revoked_at IS NULL" in sql and "expires_at >" in sql and "apikey.is_active" in sql
    assert db.statements[0].compile().params["token_hash_1"] == hashlib.sha256(b"esct_abc").hexdigest()


@pytest.mark.asyncio
async def test_an_unknown_expired_or_revoked_token_is_rejected():
    principal = await get_optional_principal(HTTPAuthorizationCredentials(scheme="Bearer", credentials="esct_gone"), _db_returning(None))
    assert principal is None


@pytest.mark.asyncio
async def test_an_api_key_authenticates_project_wide():
    key = ApiKey(id=uuid.uuid4(), project_id=PROJECT, key_hash="h", is_active=True)
    principal = await get_optional_principal(HTTPAuthorizationCredentials(scheme="Bearer", credentials="raw-key"), _db_returning(key))
    assert principal == Principal(project_id=PROJECT, api_key_id=key.id)


# ── Routes ─────────────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client(mock_db_session, mock_redis, mock_mongo, mock_s3):
    app.dependency_overrides[get_db] = lambda: mock_db_session
    app.dependency_overrides[get_redis] = lambda: mock_redis
    app.dependency_overrides[get_mongo] = lambda: mock_mongo
    app.dependency_overrides[get_s3] = lambda: mock_s3
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


def _as(principal):
    app.dependency_overrides[get_optional_principal] = lambda: principal


def _db_rows(mock_db_session, *rows):
    result = MagicMock()
    result.scalar_one_or_none.side_effect = list(rows)
    mock_db_session.execute.return_value = result


@pytest.mark.asyncio
@pytest.mark.parametrize("principal", [BOB, OTHER_PROJECT_KEY, None])
async def test_another_callers_pointer_reads_as_missing(client, mock_db_session, principal):
    pointer = _pointer("caller:alice")
    _as(principal)
    for method, route, body in [("get", "", None), ("get", "/describe", None), ("post", "/select", {"path": "$"}),
                                ("post", "/sql", {"sql": "SELECT 1"}), ("post", "/derive", {"op": "select", "expression": "$"})]:
        _db_rows(mock_db_session, pointer, pointer)
        response = await getattr(client, method)(f"/storage/{pointer.esca_id}{route}", **({"json": body} if body else {}))
        expected = 401 if principal is None and route else 404  # ops need credentials at all; reads say "not found"
        assert response.status_code == expected, (route, response.text)


@pytest.mark.asyncio
async def test_the_owner_reads_its_pointer(client, mock_db_session, mock_redis):
    pointer = _pointer("caller:alice")
    _as(ALICE)
    _db_rows(mock_db_session, pointer)
    mock_redis.get_payload.return_value = b'{"a": 1}'
    response = await client.get(f"/storage/{pointer.esca_id}")
    assert response.status_code == 200 and response.json() == {"a": 1}


@pytest.mark.asyncio
async def test_expiry_is_not_revealed_to_other_callers(client, mock_db_session):
    pointer = _pointer("caller:alice", expires_at=datetime.utcnow() - timedelta(seconds=1))
    _as(BOB)
    _db_rows(mock_db_session, pointer)
    assert (await client.get(f"/storage/{pointer.esca_id}")).status_code == 404
    _as(ALICE)
    _db_rows(mock_db_session, pointer)
    assert (await client.get(f"/storage/{pointer.esca_id}")).status_code == 410


@pytest.mark.asyncio
async def test_a_save_belongs_to_the_saving_scope(client, mock_db_session):
    _as(ALICE)
    _db_rows(mock_db_session, Project(id=PROJECT, name="p", quota_bytes=10_000_000))
    response = await client.post("/storage/save", content=b'{"a": 1}', headers={"content-type": "application/json"})
    assert response.status_code == 200
    saved = mock_db_session.add.call_args.args[0]
    assert saved.scope == "caller:alice" and saved.project_id == PROJECT


@pytest.mark.asyncio
async def test_derived_data_stays_in_its_source_scope(client, mock_db_session, mock_redis):
    pointer = _pointer("caller:alice")
    _as(ALICE)
    _db_rows(mock_db_session, pointer, Project(id=PROJECT, name="p", quota_bytes=10_000_000))
    mock_redis.get_payload.return_value = json.dumps([{"id": 1}, {"id": 2}]).encode()
    response = await client.post(f"/storage/{pointer.esca_id}/derive", json={"op": "jmespath", "expression": "[*].id"})
    assert response.status_code == 200, response.text
    child = mock_db_session.add.call_args.args[0]
    assert child.scope == "caller:alice" and child.parent_id == pointer.esca_id


@pytest.mark.asyncio
async def test_another_callers_pointer_cannot_be_copied(client, mock_db_session):
    pointer = _pointer("caller:alice")
    _as(BOB)
    _db_rows(mock_db_session, pointer)
    assert (await client.post(f"/storage/{pointer.esca_id}/copy")).status_code == 404
    mock_db_session.add.assert_not_called()


@pytest.mark.asyncio
async def test_scoped_data_is_never_patched_in_place(client, mock_db_session):
    pointer = _pointer("caller:alice", )
    pointer.tier = "mongo"
    _as(ALICE)
    _db_rows(mock_db_session, pointer)
    response = await client.post(f"/storage/{pointer.esca_id}/patch", json={"patch": [{"op": "add", "path": "/a", "value": 1}]})
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_delete_is_limited_to_the_owner(client, mock_db_session, mock_redis):
    pointer = _pointer("caller:alice")
    _as(BOB)
    _db_rows(mock_db_session, pointer)
    assert (await client.delete(f"/storage/{pointer.esca_id}")).status_code == 404
    mock_db_session.delete.assert_not_called()

    _as(ALICE)
    _db_rows(mock_db_session, pointer)
    response = await client.delete(f"/storage/{pointer.esca_id}")
    assert response.status_code == 200
    mock_db_session.delete.assert_awaited_once_with(pointer)
    mock_redis.delete_payload.assert_awaited_once_with("k")


@pytest.mark.asyncio
async def test_delete_needs_credentials(client):
    _as(None)
    assert (await client.delete(f"/storage/{uuid.uuid4()}")).status_code == 401


# ── Issuing and revoking tokens ────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_only_api_keys_issue_tokens_for_their_own_project(client, mock_db_session):
    key = ApiKey(id=uuid.uuid4(), project_id=PROJECT, key_hash="h", is_active=True)
    app.dependency_overrides[get_current_api_key] = lambda: key
    response = await client.post("/storage/tokens", json={"scope": "caller:alice", "ttl_seconds": 600})
    assert response.status_code == 200
    body = response.json()
    assert body["token"].startswith(auth.SCOPED_TOKEN_PREFIX) and body["scope"] == "caller:alice"
    stored = mock_db_session.add.call_args.args[0]
    assert stored.project_id == PROJECT and stored.api_key_id == key.id
    assert stored.token_hash == hashlib.sha256(body["token"].encode()).hexdigest()  # never the raw token
    assert timedelta(seconds=590) < stored.expires_at - datetime.utcnow() <= timedelta(seconds=600)


@pytest.mark.asyncio
@pytest.mark.parametrize("body", [{"scope": ""}, {"scope": "a b"}, {"scope": "x" * 129}, {"scope": "a", "ttl_seconds": 10},
                                  {"scope": "a", "ttl_seconds": 100_000}, {"scope": "a", "extra": 1}])
async def test_token_requests_are_validated(client, body):
    app.dependency_overrides[get_current_api_key] = lambda: ApiKey(id=uuid.uuid4(), project_id=PROJECT, key_hash="h", is_active=True)
    assert (await client.post("/storage/tokens", json=body)).status_code == 422


@pytest.mark.asyncio
async def test_tokens_cannot_be_issued_without_an_api_key(client):
    assert (await client.post("/storage/tokens", json={"scope": "caller:alice"})).status_code in (401, 403)


@pytest.mark.asyncio
async def test_revoking_a_token(client, mock_db_session):
    app.dependency_overrides[get_current_api_key] = lambda: ApiKey(id=uuid.uuid4(), project_id=PROJECT, key_hash="h", is_active=True)
    token = ScopedToken(project_id=PROJECT, api_key_id=uuid.uuid4(), scope="caller:alice", token_hash="h", expires_at=datetime.utcnow())
    _db_rows(mock_db_session, token)
    assert (await client.delete(f"/storage/tokens/{token.id}")).status_code == 200
    assert token.revoked_at is not None
    _db_rows(mock_db_session, None)  # another project's token is not found
    assert (await client.delete(f"/storage/tokens/{uuid.uuid4()}")).status_code == 404


# ── A failed commit leaves no reference ────────────────────────────────────────

@pytest.mark.asyncio
async def test_a_failed_commit_removes_the_stored_payload(mock_db_session, mock_redis):
    mock_db_session.commit.side_effect = RuntimeError("connection lost")
    with pytest.raises(RuntimeError):
        await commit_or_discard(mock_db_session, "redis", "key-1", mock_redis, None, None)
    mock_db_session.rollback.assert_awaited_once()
    mock_redis.delete_payload.assert_awaited_once_with("key-1")


@pytest.mark.asyncio
async def test_the_purge_removes_dead_tokens(mock_db_session):
    from broker_app.api.mgmt import run_data_purge

    empty = MagicMock()
    empty.scalars.return_value.all.return_value = []
    mock_db_session.execute.return_value = empty
    await run_data_purge(mock_db_session, None, None, None)
    statements = [str(call.args[0]) for call in mock_db_session.execute.call_args_list]
    assert any(s.startswith("DELETE FROM scopedtoken") and "expires_at" in s and "revoked_at" in s for s in statements)


# ── Metadata without the payload; further SQL tables under the same access rule ─

@pytest.mark.asyncio
async def test_metadata_describe_never_reads_the_payload(client, mock_db_session, mock_redis):
    pointer = _pointer("caller:alice", size_bytes=1234, expires_at=datetime.utcnow() + timedelta(hours=1), meta={"tool_name": "list_orders"})
    _as(ALICE)
    _db_rows(mock_db_session, pointer)
    mock_redis.exists.return_value = True
    response = await client.get(f"/storage/{pointer.esca_id}/describe", params={"detail": "metadata"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["detail"] == "metadata" and body["available"] is True and body["tier"] == "redis"
    assert body["size_bytes"] == 1234 and body["provenance"] == {"tool_name": "list_orders"}
    assert 3500 < body["ttl_remaining_seconds"] <= 3600 and body["created_at"]
    mock_redis.get_payload.assert_not_called()


@pytest.mark.asyncio
async def test_metadata_reports_a_lost_payload_as_unavailable(client, mock_db_session, mock_redis):
    pointer = _pointer("caller:alice")
    _as(ALICE)
    _db_rows(mock_db_session, pointer)
    mock_redis.exists.return_value = False
    assert (await client.get(f"/storage/{pointer.esca_id}/describe", params={"detail": "metadata"})).json()["available"] is False


@pytest.mark.asyncio
async def test_metadata_follows_the_access_rule(client, mock_db_session):
    pointer = _pointer("caller:alice", expires_at=datetime.utcnow() - timedelta(seconds=1))
    _as(BOB)
    _db_rows(mock_db_session, pointer)
    assert (await client.get(f"/storage/{pointer.esca_id}/describe", params={"detail": "metadata"})).status_code == 404
    _as(ALICE)
    _db_rows(mock_db_session, pointer)
    assert (await client.get(f"/storage/{pointer.esca_id}/describe", params={"detail": "metadata"})).status_code == 410


@pytest.mark.asyncio
async def test_a_further_table_of_another_caller_reads_as_missing(client, mock_db_session, mock_redis):
    mine, theirs = _pointer("caller:alice"), _pointer("caller:bob")
    _as(ALICE)
    _db_rows(mock_db_session, mine, theirs)
    mock_redis.get_payload.return_value = json.dumps([{"id": 1}]).encode()
    response = await client.post(f"/storage/{mine.esca_id}/sql", json={"sql": "SELECT * FROM b", "tables": {"b": {"esca_id": str(theirs.esca_id)}}})
    assert response.status_code == 404 and response.json()["detail"]["code"] == "REF_NOT_FOUND"


@pytest.mark.asyncio
async def test_derived_data_from_several_tables_keeps_their_lineage_and_earliest_expiry(client, mock_db_session, mock_redis):
    soon, later = datetime.utcnow() + timedelta(hours=1), datetime.utcnow() + timedelta(hours=5)
    main, other = _pointer("caller:alice", expires_at=later), _pointer("caller:alice", expires_at=soon)
    _as(ALICE)
    _db_rows(mock_db_session, main, other, Project(id=PROJECT, name="p", quota_bytes=10_000_000))
    mock_redis.get_payload.return_value = json.dumps([{"id": 1}, {"id": 2}]).encode()
    response = await client.post(f"/storage/{main.esca_id}/derive", json={
        "op": "sql", "expression": "SELECT id FROM data EXCEPT SELECT id FROM b", "tables": {"b": {"esca_id": str(other.esca_id)}},
    })
    assert response.status_code == 200, response.text
    child = mock_db_session.add.call_args.args[0]
    assert child.expires_at == soon and child.parent_id == main.esca_id and child.scope == "caller:alice"
    assert child.meta["tables"] == {"b": str(other.esca_id)}
