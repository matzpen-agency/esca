import asyncio
import os
import json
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
        types.Tool(
            name="esca_sql_query",
            description="Execute a SQL query against a Parquet or CSV file in S3. Returns aggregated results or specific rows.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the S3 file."},
                    "sql": {"type": "string", "description": "The SQL query to run (use 'data' as the table name)."},
                },
                "required": ["esca_id", "sql"],
            },
        ),
        types.Tool(
            name="esca_profile_schema",
            description="Get column names, types, and basic stats for a Parquet/CSV file in S3.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the S3 file."},
                },
                "required": ["esca_id"],
            },
        ),
        types.Tool(
            name="esca_regex_search",
            description="Execute a Regex search against a large file in S3, returning only matching lines.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the target file."},
                    "pattern": {"type": "string", "description": "The Regex pattern to search for."},
                },
                "required": ["esca_id", "pattern"],
            },
        ),
        types.Tool(
            name="esca_mongo_project",
            description="Retrieve specific fields from a large JSON document using dot-notation.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the JSON document."},
                    "fields": {"type": "array", "items": {"type": "string"}, "description": "List of fields to retrieve (e.g., ['profile.name'])."},
                },
                "required": ["esca_id", "fields"],
            },
        ),
        types.Tool(
            name="esca_mongo_patch",
            description="Modify an existing JSON document in-place using MongoDB commands or JSON Patch.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the document."},
                    "patch": {"type": "object", "description": "The update command (e.g., {'$set': {'key': 'val'}}) or JSON Patch array."},
                },
                "required": ["esca_id", "patch"],
            },
        ),
        types.Tool(
            name="esca_mongo_slice",
            description="Retrieve a slice of a large array within a JSON document, optionally with a filter.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the document."},
                    "field": {"type": "string", "description": "The array field to slice."},
                    "start": {"type": "integer", "description": "Start index."},
                    "end": {"type": "integer", "description": "End index."},
                    "filter": {"type": "object", "description": "Optional MongoDB filter for array elements."},
                },
                "required": ["esca_id", "field"],
            },
        ),
        types.Tool(
            name="esca_mongo_aggregate",
            description="Perform math or aggregation on JSON data using MongoDB's pipeline.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the document."},
                    "pipeline": {"type": "array", "items": {"type": "object"}, "description": "The MongoDB aggregation pipeline."},
                },
                "required": ["esca_id", "pipeline"],
            },
        ),
        types.Tool(
            name="esca_validate_json",
            description="Validate a JSON document against a strict JSON Schema.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the document."},
                    "schema": {"type": "object", "description": "The JSON Schema to validate against."},
                },
                "required": ["esca_id", "schema"],
            },
        ),
        types.Tool(
            name="esca_json_to_markdown",
            description="Convert a JSON array or document to a clean Markdown table.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The Esca ID of the document."},
                    "fields": {"type": "array", "items": {"type": "string"}, "description": "Optional fields to include in the table."},
                },
                "required": ["esca_id"],
            },
        ),
        types.Tool(
            name="esca_json_diff",
            description="Compare two JSON documents and return a summary of changes.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The first document ID."},
                    "other_id": {"type": "string", "description": "The second document ID."},
                },
                "required": ["esca_id", "other_id"],
            },
        ),
        types.Tool(
            name="esca_copy_pointer",
            description="Copy a read-only Esca pointer into your own project so you can modify it. Use this if you get a permissions error when trying to write.",
            inputSchema={
                "type": "object",
                "properties": {
                    "esca_id": {"type": "string", "description": "The original Esca ID to copy."},
                },
                "required": ["esca_id"],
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
        data = await client.load_head(esca_id)
        text_data = data.decode("utf-8", errors="ignore")
        if len(text_data) > 10000:
            text_data = text_data[:10000] + "... [truncated]"
        return [types.TextContent(type="text", text=text_data)]

    elif name == "esca_run_analysis":
        esca_id = arguments.get("esca_id", "")
        code = arguments.get("code", "")
        import httpx
        async with httpx.AsyncClient(timeout=60.0) as http:
            resp = await http.post(
                f"{COMPUTE_URL}/compute/execute",
                json={"esca_id": esca_id, "code": code}
            )
            resp.raise_for_status()
            result = resp.json()
        return [types.TextContent(type="text", text=f"Analysis completed.\nSTDOUT: {result.get('stdout', '')}\nResult Esca ID: {result.get('result_esca_id', 'N/A')}")]

    elif name == "esca_sql_query":
        res = await client.query_sql(arguments["esca_id"], arguments["sql"])
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_profile_schema":
        res = await client.profile_columns(arguments["esca_id"])
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_regex_search":
        res = await client.regex_search(arguments["esca_id"], arguments["pattern"])
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_mongo_project":
        res = await client.project_fields(arguments["esca_id"], arguments["fields"])
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_mongo_patch":
        res = await client.patch_document(arguments["esca_id"], arguments["patch"])
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_mongo_slice":
        res = await client.slice_array(
            arguments["esca_id"], 
            arguments["field"], 
            arguments.get("start", 0), 
            arguments.get("end", 10), 
            arguments.get("filter")
        )
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_mongo_aggregate":
        res = await client.aggregate(arguments["esca_id"], arguments["pipeline"])
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_validate_json":
        res = await client.validate_schema(arguments["esca_id"], arguments["schema"])
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_json_to_markdown":
        res = await client.to_markdown(arguments["esca_id"], arguments.get("fields"))
        return [types.TextContent(type="text", text=res.get("markdown", ""))]

    elif name == "esca_json_diff":
        res = await client.diff_documents(arguments["esca_id"], arguments["other_id"])
        return [types.TextContent(type="text", text=json.dumps(res, indent=2))]

    elif name == "esca_copy_pointer":
        res = await client.copy_pointer(arguments["esca_id"])
        return [types.TextContent(type="text", text=f"Pointer copied successfully. New Esca ID: {res['esca_id']}")]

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
