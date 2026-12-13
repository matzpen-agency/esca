"""EscaClient(scope=...) acts as one caller: it issues, uses and renews a scoped token."""
import asyncio
import json

import httpx
import pytest

from esca_sdk import EscaClient


class _Broker:
    def __init__(self):
        self.issued: list[dict] = []
        self.calls: list[tuple[str, str]] = []
        self.rejected: set[str] = set()

    def handle(self, request: httpx.Request) -> httpx.Response:
        auth = request.headers["authorization"].removeprefix("Bearer ")
        if request.url.path.endswith("/storage/tokens") and request.method == "POST":
            assert auth == "project-key"
            body = json.loads(request.content)
            self.issued.append(body)
            return httpx.Response(200, json={"token": f"esct_{len(self.issued)}", "token_id": "t", "scope": body["scope"], "expires_at": "x"})
        self.calls.append((request.url.path, auth))
        if auth in self.rejected:
            return httpx.Response(401, json={"detail": "revoked"})
        return httpx.Response(200, json={"value": 1, "esca_id": "e", "size_bytes": 2})


def _client(broker: _Broker, **kwargs) -> EscaClient:
    client = EscaClient("project-key", "http://esca", **kwargs)
    client.client._transport = httpx.MockTransport(broker.handle)
    return client


@pytest.mark.asyncio
async def test_a_scoped_client_never_sends_the_project_key_with_data():
    broker = _Broker()
    client = _client(broker, scope="user:alice", token_ttl_seconds=600)
    await client.save_data(b"{}", content_type="application/json")
    await client.select("e")
    assert broker.issued == [{"scope": "user:alice", "ttl_seconds": 600}]
    assert [auth for _, auth in broker.calls] == ["esct_1", "esct_1"]


@pytest.mark.asyncio
async def test_concurrent_requests_share_one_token():
    broker = _Broker()
    client = _client(broker, scope="user:alice")
    await asyncio.gather(*(client.select("e") for _ in range(20)))
    assert len(broker.issued) == 1


@pytest.mark.asyncio
async def test_the_token_is_renewed_before_it_expires(monkeypatch):
    import esca_sdk.client as module

    clock = [100.0]
    monkeypatch.setattr(module.time, "monotonic", lambda: clock[0])
    broker = _Broker()
    client = _client(broker, scope="user:alice", token_ttl_seconds=1000)
    await client.select("e")
    clock[0] += 790
    await client.select("e")
    clock[0] += 20  # past 80% of the lifetime
    await client.select("e")
    assert len(broker.issued) == 2


@pytest.mark.asyncio
async def test_a_rejected_token_is_replaced_once():
    broker = _Broker()
    client = _client(broker, scope="user:alice")
    await client.select("e")
    broker.rejected.add("esct_1")
    assert await client.select("e") == 1
    assert len(broker.issued) == 2 and broker.calls[-1][1] == "esct_2"


@pytest.mark.asyncio
async def test_without_a_scope_the_project_key_is_used():
    broker = _Broker()
    client = _client(broker)
    await client.select("e")
    assert broker.calls == [("/storage/e/select", "project-key")] and not broker.issued


@pytest.mark.asyncio
async def test_token_management_with_the_project_key():
    broker = _Broker()
    client = _client(broker)
    issued = await client.issue_token("user:bob", ttl_seconds=120)
    assert issued["scope"] == "user:bob" and broker.issued == [{"scope": "user:bob", "ttl_seconds": 120}]
    await client.revoke_token("t")
    await client.delete("e")
    assert broker.calls[-2:] == [("/storage/tokens/t", "project-key"), ("/storage/e", "project-key")]
