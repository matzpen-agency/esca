import asyncio
import os
from typing import Any, Optional
from mcp.server.models import InitializationOptions
from mcp.server import NotificationOptions, Server
from mcp.server.stdio import stdio_server
import mcp.types as types
from esca_sdk import EscaClient

# Configuration
BROKER_URL = os.environ.get("ESCA_BROKER_URL", "http://localhost:8000")
COMPUTE_URL = os.environ.get("ESCA_COMPUTE_URL", "http://localhost:8001")
API_KEY = os.environ.get("ESCA_API_KEY", "")

# Initialize client
client = EscaClient(api_key=API_KEY, base_url=BROKER_URL)

server = Server("esca-mcp")

@server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    """
    List available tools for Esca integration.
    """
    return [
        types.Tool(
            name="esca_save_data",
            description="Save a heavy payload (text or JSON) to Esca's tiered storage and get an Esca ID pointer.",
            inputSchema={
                "type": "object",
                "properties": {
                    "data": {"type": "string", "description": "The data content to save."},
                },
                "required": ["data"],
            },
        ),
        types.Tool(
            name="esca_load_head",
            description="Retrieve the beginning or full content of a payload from Esca tiered storage using its ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The unique Esca ID of the payload."},
                },
                "required": ["esca_id"],
            },
        ),
        types.Tool(
            name="esca_run_analysis",
            description="Execute Python analysis code (e.g., Pandas) securely on a stored Esca payload.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The target Esca ID for analysis."},
                    "code": {"type": "string", "description": "The Python code to execute. Use get_data() to access the payload."},
                },
                "required": ["esca_id", "code"],
            },
        ),
    ]

@server.call_tool()
async def handle_call_tool(
    name: str, arguments: dict[str, Any] | None
) -> list[types.TextContent | types.ImageContent | types.EmbeddedResource]:
    """
    Handle tool execution calls.
    """
    if not arguments:
        raise ValueError("Missing arguments")

    if name == "esca_save_data":
        data = arguments.get("data", "")
        result = await client.save_data(data.encode("utf-8"))
        return [types.TextContent(type="text", text=f"Data saved successfully. Esca ID: {result['esca_id']} (Tier: {result['tier']})")]

    elif name == "esca_load_head":
        esca_id = arguments.get("esca_id", "")
        # For MCP, we might just return the first 10k characters if it's too big, 
        # but here we'll try to return it all or a summary.
        data = await client.load_head(esca_id)
        text_data = data.decode("utf-8", errors="ignore")
        if len(text_data) > 10000:
            text_data = text_data[:10000] + "... [truncated]"
        return [types.TextContent(type="text", text=text_data)]

    elif name == "esca_run_analysis":
        esca_id = arguments.get("esca_id", "")
        code = arguments.get("code", "")
        
        # We call the compute service directly via httpx
        import httpx
        async with httpx.AsyncClient(timeout=60.0) as http:
            resp = await http.post(
                f"{COMPUTE_URL}/compute/execute",
                json={"esca_id": esca_id, "code": code}
            )
            resp.raise_for_status()
            result = resp.json()
            
        return [types.TextContent(type="text", text=f"Analysis completed.\nSTDOUT: {result.get('stdout', '')}\nResult Esca ID: {result.get('result_esca_id', 'N/A')}")]

    else:
        raise ValueError(f"Unknown tool: {name}")

async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="esca-mcp",
                server_version="0.1.0",
                capabilities=server.get_capabilities(
                    notification_options=NotificationOptions(),
                    experimental_capabilities={},
                ),
            ),
        )

if __name__ == "__main__":
    asyncio.run(main())
