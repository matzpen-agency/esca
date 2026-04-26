import json
from typing import Any, Optional
import dictdiffer
import jsonschema

def json_to_markdown(data: Any, fields: Optional[list[str]] = None) -> str:
    """Converts a JSON list of objects to a Markdown table."""
    if not isinstance(data, list) or not data:
        return str(data)
    
    # If it's a list of dicts
    if isinstance(data[0], dict):
        if not fields:
            # Infer fields from first item
            fields = list(data[0].keys())
        
        header = "| " + " | ".join(fields) + " |"
        separator = "| " + " | ".join(["---"] * len(fields)) + " |"
        rows = []
        for item in data:
            row = "| " + " | ".join(str(item.get(f, "")) for f in fields) + " |"
            rows.append(row)
        
        return "\n".join([header, separator] + rows)
    
    return str(data)

def json_diff(doc1: dict, doc2: dict) -> list[dict]:
    """Returns a lightweight summary of changes between two JSON documents."""
    
    result = []
    for diff in dictdiffer.diff(doc1, doc2):
        action, path, value = diff
        result.append({
            "action": action,
            "path": path if isinstance(path, str) else ".".join(map(str, path)),
            "details": value
        })
    return result

def validate_json_schema(data: dict, schema: dict):
    """Validates data against a JSON schema. Raises ValidationError if invalid."""
    jsonschema.validate(instance=data, schema=schema)
