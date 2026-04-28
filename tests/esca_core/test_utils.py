import pytest
from jsonschema.exceptions import ValidationError
from esca_core.utils import json_to_markdown, json_diff, validate_json_schema

def test_json_to_markdown_list_of_dicts():
    data = [{"name": "Alice", "age": 30}, {"name": "Bob", "age": 25}]
    md = json_to_markdown(data)
    expected = "| name | age |\n| --- | --- |\n| Alice | 30 |\n| Bob | 25 |"
    assert md == expected

def test_json_to_markdown_with_fields():
    data = [{"name": "Alice", "age": 30}, {"name": "Bob", "age": 25}]
    md = json_to_markdown(data, fields=["name"])
    expected = "| name |\n| --- |\n| Alice |\n| Bob |"
    assert md == expected

def test_json_diff():
    doc1 = {"a": 1, "b": 2}
    doc2 = {"a": 1, "b": 3, "c": 4}
    diff = json_diff(doc1, doc2)
    
    assert len(diff) == 2
    actions = [d["action"] for d in diff]
    assert "add" in actions
    assert "change" in actions

def test_validate_json_schema_valid():
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"]
    }
    data = {"name": "Test"}
    # Should not raise
    validate_json_schema(data, schema)

def test_validate_json_schema_invalid():
    schema = {
        "type": "object",
        "properties": {"name": {"type": "string"}},
        "required": ["name"]
    }
    data = {"age": 25}
    with pytest.raises(ValidationError):
        validate_json_schema(data, schema)
