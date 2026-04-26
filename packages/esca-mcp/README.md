# Esca MCP Server 🐙

This package implements a [Model Context Protocol (MCP)](https://modelcontextprotocol.io/) server for Esca. It allows LLMs (like Claude) to interact with Esca's tiered storage and sandboxed compute environment directly through tools.

## 🛠️ Tools Provided

- `esca_save_data`: Save large payloads to Esca and get a pointer ID.
- `esca_load_head`: Retrieve content (or a summary) from an Esca ID.
- `esca_run_analysis`: Execute Python code securely on a stored payload.

## ⚙️ Configuration

The server is configured via environment variables:

- `ESCA_BROKER_URL`: URL of the Esca Broker (default: `http://localhost:8000`).
- `ESCA_COMPUTE_URL`: URL of the Esca Compute service (default: `http://localhost:8001`).
- `ESCA_API_KEY`: Your project API key.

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
