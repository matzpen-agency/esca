"""esca-mcp: the shared esca_* tool vocabulary, typed errors, budgets, and skill consistency."""
import json
import re
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
import pytest

pytest.importorskip("mcp")

from mcp.server.fastmcp.exceptions import ToolError  # noqa: E402

from esca_mcp import server  # noqa: E402
from esca_sdk.skill import instructions  # noqa: E402

ID = "123e4567-e89b-12d3-a456-426614174000"
REF = f"esca://{ID}"
SKILL_DIR = Path(__file__).resolve().parents[2] / "skills" / "esca"
SHARED = {"esca_describe", "esca_peek", "esca_query", "esca_search", "esca_transform", "esca_patch"}


async def _tools() -> dict:
    return {tool.name: tool for tool in await server.mcp.list_tools()}


async def test_serves_the_shared_vocabulary_and_the_legacy_tools():
    tools = await _tools()
    assert SHARED | {"esca_save"} <= set(tools)
    assert {"esca_load_head", "esca_sql_query", "esca_mongo_patch", "esca_copy_pointer"} <= set(tools)
    assert tools["esca_load_head"].description.startswith("(Legacy")
    assert server.mcp.instructions == instructions("direct")


async def test_every_tool_the_skill_names_exists():
    named = set()
    for path in [SKILL_DIR / "SKILL.md", *SKILL_DIR.glob("references/*.md"), *SKILL_DIR.glob("condensed/*.md"), *SKILL_DIR.glob("examples/*.md")]:
        named |= set(re.findall(r"\besca_[a-z_]+\b", path.read_text()))
    named -= {"esca_handle", "esca_error", "esca_id", "esca_unavailable"}
    assert named <= set(await _tools()), named - set(await _tools())


async def test_describe_returns_the_broker_summary():
    with patch.object(server.client, "describe", AsyncMock(return_value={"record_count": 3})) as describe:
        result = await server.esca_describe(REF)
    describe.assert_awaited_once_with(ID)
    assert result == {"ref": REF, "record_count": 3}


async def test_peek_budget_is_bytes_equal_to_tokens():
    with patch.object(server.client, "peek", AsyncMock(return_value={"items": []})) as peek:
        await server.esca_peek(f"{REF}#$.orders", cursor=4, limit=10, max_tokens=700)
    peek.assert_awaited_once_with(ID, "$.orders", 4, 10, max_bytes=700)


async def test_materialized_query_returns_the_new_ref():
    derived = {"esca_id": "999e4567-e89b-12d3-a456-426614174000", "parent_id": ID, "size_bytes": 10}
    with patch.object(server.client, "derive", AsyncMock(return_value=derived)) as derive:
        result = await server.esca_query(REF, "SELECT id FROM data", materialize=True)
    derive.assert_awaited_once_with(ID, "sql", "SELECT id FROM data", path=None)
    assert result["ref"] == "esca://999e4567-e89b-12d3-a456-426614174000" and result["parent_ref"] == REF


def _status_error(status: int, detail) -> httpx.HTTPStatusError:
    request = httpx.Request("GET", "http://esca/x")
    return httpx.HTTPStatusError("err", request=request, response=httpx.Response(status, json={"detail": detail}, request=request))


@pytest.mark.parametrize(
    "error, code, retryable",
    [
        (_status_error(422, {"code": "PATH_NO_MATCH", "message": "no"}), "PATH_NO_MATCH", True),
        (_status_error(410, "Pointer expired"), "REF_EXPIRED", False),
        (_status_error(404, "Pointer not found"), "REF_NOT_FOUND", False),
        (httpx.ConnectError("down"), "ESCA_UNAVAILABLE", True),
    ],
)
async def test_failures_are_typed_tool_errors(error, code, retryable):
    with patch.object(server.client, "describe", AsyncMock(side_effect=error)):
        with pytest.raises(ToolError) as raised:
            await server.esca_describe(REF)
    body = json.loads(str(raised.value))
    assert (body["kind"], body["code"], body["retryable"]) == ("esca_error", code, retryable)


async def test_whole_data_tools_reject_a_path():
    with pytest.raises(ToolError) as raised:
        await server.esca_transform(f"{REF}#$.orders", "[].id")
    assert json.loads(str(raised.value))["code"] == "INVALID_ARGUMENT"


async def test_malformed_refs_are_rejected_before_any_broker_call():
    with patch.object(server.client, "describe", AsyncMock()) as describe:
        with pytest.raises(ToolError, match="esca:// reference"):
            await server.mcp.call_tool("esca_describe", {"ref": "esca://nope"})
    describe.assert_not_awaited()


def test_a_scope_makes_the_server_act_as_one_caller(monkeypatch):
    import importlib

    monkeypatch.setenv("ESCA_SCOPE", "user:alice")
    try:
        assert importlib.reload(server).client.scope == "user:alice"
    finally:
        monkeypatch.delenv("ESCA_SCOPE")
        importlib.reload(server)
    assert server.client.scope is None


def test_examples_only_show_supported_paths():
    # Every #path in the examples must parse with the broker's JSONPath subset.
    from esca_core.ops import jsonpath

    for example in sorted(SKILL_DIR.glob("examples/*.md")):
        for path in re.findall(r'esca://[^\s"#]+#(\$[^"]*)"', example.read_text()):  # quoted refs, which may contain spaces
            jsonpath.parse(path)
