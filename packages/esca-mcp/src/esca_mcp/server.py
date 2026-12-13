"""
Esca MCP server: lets an agent keep large data out of its context.

The esca_* tools (save, describe, peek, query, search, transform, patch) share their
names, arguments and semantics with the Esca tools of the Jarvis gateway, so one agent
skill (skills/esca) covers both. They work on every storage tier and return bounded
results; failures are MCP errors whose text is a typed esca_error. Older, tier-specific
tools are still served for existing clients and say so in their descriptions.

    esca-mcp                                   # stdio
    esca-mcp --transport streamable-http --port 7020
    esca-mcp --scope user:alice                # act as one caller scope (see below)
Configuration: ESCA_BROKER_URL, ESCA_API_KEY, ESCA_COMPUTE_URL, ESCA_SCOPE.

With a scope (ESCA_SCOPE or --scope), the server saves and reads only that scope's data:
it issues itself a scoped token with ESCA_API_KEY and renews it, so the agent never holds
the project key, and refs of other scopes read as REF_NOT_FOUND. Run one server (or one
process) per end user. Without a scope it acts on the whole project, as before.
"""
import argparse
import json
import os
from typing import Annotated, Any, Literal

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from pydantic import AfterValidator, Field

from esca_sdk import EscaClient
from esca_sdk.skill import instructions


BROKER_URL = os.environ.get("ESCA_BROKER_URL", "http://localhost:8000")
COMPUTE_URL = os.environ.get("ESCA_COMPUTE_URL", "http://localhost:8001")
API_KEY = os.environ.get("ESCA_API_KEY", "")
SCOPE = os.environ.get("ESCA_SCOPE") or None

client = EscaClient(api_key=API_KEY, base_url=BROKER_URL, scope=SCOPE)
mcp = FastMCP("esca-mcp", instructions=instructions("direct"))


def _check_ref(value: str) -> str:
    _split_ref(value)  # raises ValueError with the expected format
    return value


Ref = Annotated[str, AfterValidator(_check_ref), Field(description="esca://<id>, optionally #<JSONPath>")]


def _split_ref(ref: str) -> tuple[str, str | None]:
    if not ref.startswith("esca://"):
        raise ValueError("must be an esca:// reference: esca://<id>, optionally #<JSONPath> starting with $")
    target, _, path = ref[len("esca://"):].partition("#")
    if len(target) != 36 or (path and not path.startswith("$")):
        raise ValueError("must be an esca:// reference: esca://<id>, optionally #<JSONPath> starting with $")
    return target, path or None


def _error(code: str, message: str, retryable: bool) -> ToolError:
    return ToolError(json.dumps({"kind": "esca_error", "code": code, "message": message, "retryable": retryable}))


_STATUS_CODES = {404: "REF_NOT_FOUND", 410: "REF_EXPIRED", 413: "RESULT_TOO_LARGE", 415: "UNSUPPORTED_CONTENT_TYPE", 422: "PATH_NO_MATCH"}
_RETRYABLE = {"PATH_NO_MATCH", "INVALID_PATH", "INVALID_SQL", "INVALID_EXPRESSION", "INVALID_ARGUMENT", "RESULT_TOO_LARGE", "QUERY_TIMEOUT"}


async def _call(coroutine) -> Any:
    """Run an SDK call, turning broker failures into typed esca_error tool errors."""
    try:
        return await coroutine
    except httpx.HTTPStatusError as exc:
        try:
            detail = exc.response.json().get("detail")
        except ValueError:
            detail = None
        if isinstance(detail, dict) and "code" in detail:
            raise _error(detail["code"], detail.get("message", ""), detail["code"] in _RETRYABLE) from exc
        code = _STATUS_CODES.get(exc.response.status_code, "ESCA_REQUEST_REJECTED")
        raise _error(code, str(detail or exc), code in _RETRYABLE) from exc
    except httpx.HTTPError as exc:
        raise _error("ESCA_UNAVAILABLE", f"Esca is unavailable: {type(exc).__name__}", True) from exc


def _derived(result: dict[str, Any]) -> dict[str, Any]:
    return {
        "ref": f"esca://{result['esca_id']}",
        "parent_ref": f"esca://{result['parent_id']}",
        "size_bytes": result["size_bytes"],
        "next_step": "Inspect it with esca_describe / esca_peek, or pass the ref to a tool that needs the data.",
    }


# ── esca_* tools (shared with the Jarvis gateway) ─────────────────────────────

@mcp.tool()
async def esca_save(data: str, content_type: str = "application/json", ttl_seconds: int | None = None) -> dict[str, Any]:
    """Store a large payload (e.g. a big tool result you will need again) and get its esca:// ref."""
    saved = await _call(client.save_data(data.encode("utf-8"), content_type=content_type, ttl_seconds=ttl_seconds))
    return {"ref": f"esca://{saved['esca_id']}", "size_bytes": saved["size_bytes"], "expires_at": saved.get("expires_at")}


@mcp.tool()
async def esca_describe(
    ref: Ref,
    detail: Annotated[Literal["full", "metadata"], Field(description="metadata: size, tier, timestamps, TTL left, lineage only; never reads the data")] = "full",
) -> dict[str, Any]:
    """Fields, types, value distributions and record count of stored data, with its lifecycle metadata."""
    esca_id, path = _split_ref(ref)
    if path:
        raise _error("INVALID_ARGUMENT", "esca_describe describes the whole data; pass the ref without #path.", True)
    return {"ref": ref, **await _call(client.describe(esca_id, detail))}


@mcp.tool()
async def esca_peek(
    ref: Ref,
    cursor: Annotated[int, Field(ge=0, description="next_cursor of the previous page")] = 0,
    limit: Annotated[int, Field(ge=1, le=200)] = 50,
    max_tokens: Annotated[int, Field(ge=100, le=4000)] = 1500,
) -> dict[str, Any]:
    """Read stored data page by page (items, entries, rows or lines). #<JSONPath> on the ref reads inside it."""
    esca_id, path = _split_ref(ref)
    # One byte per token is a safe upper bound for any text, so the page fits max_tokens.
    return {"ref": ref, **await _call(client.peek(esca_id, path, cursor, limit, max_bytes=max_tokens))}


@mcp.tool()
async def esca_query(
    ref: Ref,
    sql: Annotated[str, Field(min_length=1, max_length=10_000)],
    max_rows: Annotated[int, Field(ge=1, le=200)] = 50,
    materialize: Annotated[bool, Field(description="store all rows as new data; returns its ref")] = False,
    tables: Annotated[dict[str, Ref] | None, Field(description='further refs as tables by name, e.g. {"b": "esca://<id>"}: joins, EXCEPT differences', max_length=4)] = None,
) -> dict[str, Any]:
    """One read-only SQL SELECT (DuckDB) over ALL stored records as table `data`: counts, sums, filters, top-k. #<JSONPath> on the ref picks the records: an array, or an object (one row per entry, its name in column `key`). Text: one row per line (line_number, line)."""
    esca_id, path = _split_ref(ref)
    further = {name: dict(zip(("esca_id", "path"), _split_ref(other))) for name, other in (tables or {}).items()}
    if materialize:
        return _derived(await _call(client.derive(esca_id, "sql", sql, path=path, tables=further)))
    return {"ref": ref, **await _call(client.sql(esca_id, sql, path, max_rows=max_rows, max_bytes=16_000, tables=further))}


@mcp.tool()
async def esca_search(
    ref: Ref,
    pattern: Annotated[str, Field(min_length=1, max_length=500)],
    max_matches: Annotated[int, Field(ge=1, le=100)] = 20,
) -> dict[str, Any]:
    """Regex (RE2) search over stored values or lines; returns each match's location."""
    esca_id, path = _split_ref(ref)
    return {"ref": ref, **await _call(client.find(esca_id, pattern, path, max_matches))}


@mcp.tool()
async def esca_transform(ref: Ref, expression: Annotated[str, Field(min_length=1, max_length=2_000, description="e.g. orders[?status=='open'].id")]) -> dict[str, Any]:
    """Reshape stored data with JMESPath into new data (original unchanged), e.g. to pass to another tool."""
    esca_id, path = _split_ref(ref)
    if path:
        raise _error("INVALID_ARGUMENT", "esca_transform works on the whole data; put the selection in the expression.", True)
    return _derived(await _call(client.derive(esca_id, "jmespath", expression)))


@mcp.tool()
async def esca_patch(ref: Ref, operations: Annotated[list[dict[str, Any]], Field(min_length=1, max_length=200, description="RFC 6902 operations")]) -> dict[str, Any]:
    """Apply RFC 6902 JSON Patch into a new version (original unchanged)."""
    esca_id, path = _split_ref(ref)
    if path:
        raise _error("INVALID_ARGUMENT", "esca_patch works on the whole data; pass the ref without #path.", True)
    return _derived(await _call(client.derive(esca_id, "json_patch", operations)))


@mcp.tool()
async def esca_delete(ref: Ref) -> dict[str, Any]:
    """Delete stored data you no longer need (yours only). Data derived from it is not affected."""
    esca_id, path = _split_ref(ref)
    if path:
        raise _error("INVALID_ARGUMENT", "esca_delete deletes the whole data; pass the ref without #path.", True)
    await _call(client.delete(esca_id))
    return {"ref": ref, "deleted": True}


# ── Legacy tools (tier-specific; kept for existing clients) ───────────────────

@mcp.tool()
async def esca_save_data(data: str) -> str:
    """(Legacy: use esca_save.) Save a payload and get an Esca ID."""
    result = await _call(client.save_data(data.encode("utf-8")))
    return f"Data saved successfully. Esca ID: {result['esca_id']} (Tier: {result['tier']})"


@mcp.tool()
async def esca_load_head(esca_id: str) -> str:
    """(Legacy: use esca_peek, which never cuts JSON mid-value.) The first 10,000 characters of a payload."""
    text = (await _call(client.load_head(esca_id))).decode("utf-8", errors="ignore")
    return text if len(text) <= 10_000 else text[:10_000] + "... [truncated]"


@mcp.tool()
async def esca_run_analysis(esca_id: str, code: str) -> str:
    """(Legacy) Execute Python code on a stored payload in the compute sandbox; use get_data() for the payload."""
    async with httpx.AsyncClient(timeout=60.0) as http:
        response = await http.post(f"{COMPUTE_URL}/compute/execute", json={"esca_id": esca_id, "code": code})
        response.raise_for_status()
        result = response.json()
    return f"Analysis completed.\nSTDOUT: {result.get('stdout', '')}\nResult Esca ID: {result.get('result_esca_id', 'N/A')}"


@mcp.tool()
async def esca_sql_query(esca_id: str, sql: str) -> Any:
    """(Legacy, S3 tier only: use esca_query.) SQL over a Parquet/CSV file ('data' is the table)."""
    return await _call(client.query_sql(esca_id, sql))


@mcp.tool()
async def esca_profile_schema(esca_id: str) -> Any:
    """(Legacy, S3 tier only: use esca_describe.) Column names and types."""
    return await _call(client.profile_columns(esca_id))


@mcp.tool()
async def esca_regex_search(esca_id: str, pattern: str) -> Any:
    """(Legacy, S3 tier only: use esca_search.) Lines matching a regex."""
    return await _call(client.regex_search(esca_id, pattern))


@mcp.tool()
async def esca_mongo_project(esca_id: str, fields: list[str]) -> Any:
    """(Legacy, Mongo tier only: use esca_peek with #<JSONPath>.) Fields by dot-notation."""
    return await _call(client.project_fields(esca_id, fields))


@mcp.tool()
async def esca_mongo_patch(esca_id: str, patch: dict[str, Any]) -> Any:
    """(Legacy, Mongo tier only, modifies in place: use esca_patch.) MongoDB update or JSON Patch."""
    return await _call(client.patch_document(esca_id, patch))


@mcp.tool()
async def esca_mongo_slice(esca_id: str, field: str, start: int = 0, end: int = 10, filter: dict[str, Any] | None = None) -> Any:
    """(Legacy, Mongo tier only: use esca_peek.) A slice of an array field."""
    return await _call(client.slice_array(esca_id, field, start, end, filter))


@mcp.tool()
async def esca_mongo_aggregate(esca_id: str, pipeline: list[dict[str, Any]]) -> Any:
    """(Legacy, Mongo tier only: use esca_query.) A MongoDB aggregation pipeline."""
    return await _call(client.aggregate(esca_id, pipeline))


@mcp.tool()
async def esca_validate_json(esca_id: str, schema: dict[str, Any]) -> Any:
    """Validate a stored JSON document against a JSON Schema."""
    return await _call(client.validate_schema(esca_id, schema))


@mcp.tool()
async def esca_json_to_markdown(esca_id: str, fields: list[str] | None = None) -> str:
    """Convert a stored JSON array or document to a Markdown table."""
    return (await _call(client.to_markdown(esca_id, fields))).get("markdown", "")


@mcp.tool()
async def esca_json_diff(esca_id: str, other_id: str) -> Any:
    """Compare two stored JSON documents."""
    return await _call(client.diff_documents(esca_id, other_id))


@mcp.tool()
async def esca_copy_pointer(esca_id: str) -> str:
    """Copy a pointer into your own project (e.g. to modify data shared with you)."""
    result = await _call(client.copy_pointer(esca_id))
    return f"Pointer copied successfully. New Esca ID: {result['esca_id']}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Esca MCP server")
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=7020)
    parser.add_argument("--scope", default=None, help="act as this caller scope (overrides ESCA_SCOPE)")
    args = parser.parse_args()
    if args.scope:
        global client
        client = EscaClient(api_key=API_KEY, base_url=BROKER_URL, scope=args.scope)
    if args.transport == "streamable-http":
        mcp.settings.host, mcp.settings.port = args.host, args.port
    mcp.run(transport=args.transport)


if __name__ == "__main__":
    main()
