import ast
import os

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

def format_docstring(doc: str) -> str:
    if not doc:
        return "No description available."
    
    lines = doc.split('\n')
    formatted_lines = []
    in_args = False
    in_returns = False
    
    for line in lines:
        stripped = line.strip()
        if stripped.startswith('Args:'):
            formatted_lines.append("\n**Args:**")
            in_args = True
            in_returns = False
            continue
        if stripped.startswith('Returns:'):
            formatted_lines.append("\n**Returns:**")
            in_args = False
            in_returns = True
            continue
        
        if (in_args or in_returns) and stripped:
            if ':' in stripped:
                name, desc = stripped.split(':', 1)
                formatted_lines.append(f"- **{name.strip()}**: {desc.strip()}")
            else:
                formatted_lines.append(f"  {stripped}")
        else:
            if not stripped:
                in_args = False
                in_returns = False
            formatted_lines.append(line)
            
    return '\n'.join(formatted_lines)

def get_sdk_docs():
    file_path = os.path.join(root_dir, "packages/esca-sdk/src/esca_sdk/client.py")
    with open(file_path, "r") as f:
        tree = ast.parse(f.read())

    lines = ["# Esca Python SDK Reference 🐙\n"]
    lines.append("The Esca Python SDK provides a high-performance, asynchronous client for interacting with the Esca Broker.\n")
    lines.append("## 📦 Installation\n")
    lines.append("```bash\npip install esca-sdk\n```\n")
    lines.append("## 🚀 Quick Start\n")
    lines.append("```python\nimport asyncio\nfrom esca_sdk import EscaClient\n\nasync def main():\n    client = EscaClient(api_key=\"your_api_key\")\n    result = await client.save_data(b\"Hello Esca\")\n    print(f\"Saved with ID: {result['esca_id']}\")\n    await client.close()\n\nasyncio.run(main())\n```\n")
    lines.append("## 🛠️ API Reference\n")

    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == "EscaClient":
            # Process methods (both sync and async)
            methods = [n for n in node.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
            # Sort: __init__ first, then others
            methods.sort(key=lambda x: (x.name != '__init__', x.name))

            for m in methods:
                if m.name.startswith('_') and m.name != '__init__':
                    continue
                
                args = []
                for arg in m.args.args:
                    if arg.arg == 'self': continue
                    arg_str = arg.arg
                    if arg.annotation:
                        arg_str += f": {ast.unparse(arg.annotation)}"
                    args.append(arg_str)
                
                # Handle defaults
                defaults = m.args.defaults
                for i, default in enumerate(reversed(defaults)):
                    idx = len(args) - 1 - i
                    if idx >= 0:
                        args[idx] += f" = {ast.unparse(default)}"

                is_async = isinstance(m, ast.AsyncFunctionDef)
                prefix = "async " if is_async else ""
                
                sig = f"({', '.join(args)})"
                if m.returns:
                    sig += f" -> {ast.unparse(m.returns)}"

                doc = format_docstring(ast.get_docstring(m))
                
                lines.append(f"\n### `{prefix}{m.name}{sig}`")
                lines.append(f"{doc}\n")
    
    return "\n".join(lines)


def get_mcp_docs():
    file_path = os.path.join(root_dir, "packages/esca-mcp/src/esca_mcp/server.py")
    with open(file_path, "r") as f:
        content = f.read()
        tree = ast.parse(content)

    lines = ["# Esca MCP Server Reference 🐙\n"]
    lines.append("The Esca MCP server allows LLMs to interact with Esca's tiered storage and compute environment through standardized tools.\n")
    lines.append("## ⚙️ Configuration\n")
    lines.append("The MCP server is typically configured via environment variables in your MCP client (e.g., Claude Desktop).\n")
    lines.append("- `ESCA_API_KEY`: Your project API key (Required)\n")
    lines.append("- `ESCA_BROKER_URL`: Custom broker endpoint (Optional)\n")
    lines.append("## 🛠️ Available Tools\n")

    # Look for the handle_list_tools function
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "handle_list_tools":
            # Find the return statement
            for b in node.body:
                if isinstance(b, ast.Return):
                    if isinstance(b.value, ast.List):
                        for elt in b.value.elts:
                            if isinstance(elt, ast.Call):
                                # Check if it's types.Tool or Tool
                                is_tool = False
                                if isinstance(elt.func, ast.Attribute) and elt.func.attr == 'Tool':
                                    is_tool = True
                                elif isinstance(elt.func, ast.Name) and elt.func.id == 'Tool':
                                    is_tool = True
                                
                                if is_tool:
                                    # Extract name, description, inputSchema
                                    tool_info = {}
                                    schema_node = None
                                    for keyword in elt.keywords:
                                        if keyword.arg == 'name':
                                            tool_info['name'] = ast.literal_eval(keyword.value)
                                        elif keyword.arg == 'description':
                                            tool_info['description'] = ast.literal_eval(keyword.value)
                                        elif keyword.arg == 'inputSchema':
                                            schema_node = keyword.value
                                    
                                    if 'name' in tool_info:
                                        lines.append(f"\n### `{tool_info['name']}`")
                                        lines.append(f"{tool_info.get('description', 'No description.')}\n")
                                        if schema_node:
                                            lines.append("**Input Schema:**")
                                            lines.append("```json")
                                            try:
                                                import json
                                                # Convert AST dict to real dict
                                                schema_val = ast.literal_eval(schema_node)
                                                lines.append(json.dumps(schema_val, indent=2))
                                            except:
                                                lines.append(ast.unparse(schema_node))
                                            lines.append("```\n")

    return "\n".join(lines)

def main():
    sdk_md = get_sdk_docs()
    mcp_md = get_mcp_docs()
    
    output_dir = os.path.join(root_dir, "apps/esca-console/src/assets/docs")
    os.makedirs(output_dir, exist_ok=True)
    
    with open(os.path.join(output_dir, "sdk.md"), "w") as f:
        f.write(sdk_md)
    with open(os.path.join(output_dir, "mcp.md"), "w") as f:
        f.write(mcp_md)
    
    print("Documentation generated successfully via AST!")

if __name__ == "__main__":
    main()
