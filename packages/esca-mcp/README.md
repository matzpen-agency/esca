# Esca MCP Server 🐙

This package implements a [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for Esca. It allows LLMs (like Claude) to interact with Esca's tiered storage and sandboxed compute environment directly through tools.

## 🛠️ Tools Provided

These work on every storage tier, return bounded results, and share their names and arguments with the
Esca tools of the Jarvis MCP gateway, so one agent skill ([`skills/esca`](../../skills/esca/SKILL.md)) covers both:

- `esca_save`: store a large payload and get its `esca://` ref.
- `esca_describe`: fields, types, value distributions and record count; `detail="metadata"`: size, tier, timestamps, time left and lineage without reading the data.
- `esca_query`: one read-only SQL `SELECT` (DuckDB) over all records as table `data`; `tables` adds up to 4 more refs by name (joins, `EXCEPT` comparisons); `materialize=true` stores the rows as a new ref.
- `esca_peek`: read page by page; `esca://<id>#<JSONPath>` reads inside the data; items too large for a page come back summarized.
- `esca_search`: RE2 regex search with match locations.
- `esca_transform` / `esca_patch`: JMESPath / JSON Patch into a new ref (the original never changes).
- `esca_delete`: delete your own data; data derived from it is unaffected.

Failures are MCP tool errors whose text is a typed `esca_error` (`PATH_NO_MATCH`, `REF_EXPIRED`, `INVALID_SQL`, …).
The server sends condensed operating instructions at initialize (`esca_sdk.skill.instructions("direct")`).

Older, tier-specific tools (`esca_save_data`, `esca_load_head`, `esca_run_analysis`, `esca_sql_query`,
`esca_profile_schema`, `esca_regex_search`, `esca_mongo_*`, `esca_validate_json`, `esca_json_to_markdown`,
`esca_json_diff`, `esca_copy_pointer`) are still served for existing clients.

Transports: stdio (default), or `esca-mcp --transport streamable-http --port 7020`.

## ⚙️ Configuration

The server is configured via environment variables:

- `ESCA_BROKER_URL`: URL of the Esca Broker (default: `http://localhost:8000`).
- `ESCA_COMPUTE_URL`: URL of the Esca Compute service (default: `http://localhost:8001`).
- `ESCA_API_KEY`: Your project API key.
- `ESCA_SCOPE` (or `--scope`): act as one caller scope, for example one end user. The server
  issues itself a scoped token with the API key and renews it. The agent then saves and
  reads only that scope's data, and other scopes' refs read as `REF_NOT_FOUND`. Run one
  server per user. Without a scope, the server acts on the whole project.

## 🚀 Setup with Claude Desktop

Add the following to your Claude Desktop configuration (`~/Library/Application Support/Claude/claude_desktop_config.json` on macOS):

```json
{
  "mcpServers": {
    "esca": {
      "command": "uv",
      "args": [
        "--directory",
        "/path/to/esca/packages/esca-mcp",
        "run",
        "esca-mcp"
      ],
      "env": {
        "ESCA_BROKER_URL": "http://localhost:7010",
        "ESCA_COMPUTE_URL": "http://localhost:7011",
        "ESCA_API_KEY": "your_api_key_here"
      }
    }
  }
}
```

## 📦 Development

To run the MCP server locally for testing:

```bash
uv run packages/esca-mcp/src/esca_mcp/server.py
```
