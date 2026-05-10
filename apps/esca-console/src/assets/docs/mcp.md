# Esca MCP Server Reference 🐙

The Esca MCP server allows LLMs to interact with Esca's tiered storage and compute environment through standardized tools.

## ⚙️ Configuration

The MCP server is typically configured via environment variables in your MCP client (e.g., Claude Desktop).

- `ESCA_API_KEY`: Your project API key (Required)

- `ESCA_BROKER_URL`: Custom broker endpoint (Optional)

## 🛠️ Available Tools


### `esca_save_data`
Save a heavy payload (text or JSON) to Esca's tiered storage and get an Esca ID pointer.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "data": {
      "type": "string",
      "description": "The data content to save."
    }
  },
  "required": [
    "data"
  ]
}
```


### `esca_load_head`
Retrieve the beginning or full content of a payload from Esca tiered storage using its ID.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The unique Esca ID of the payload."
    }
  },
  "required": [
    "esca_id"
  ]
}
```


### `esca_run_analysis`
Execute Python analysis code (e.g., Pandas) securely on a stored Esca payload.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The target Esca ID for analysis."
    },
    "code": {
      "type": "string",
      "description": "The Python code to execute. Use get_data() to access the payload."
    }
  },
  "required": [
    "esca_id",
    "code"
  ]
}
```


### `esca_sql_query`
Execute a SQL query against a Parquet or CSV file in S3. Returns aggregated results or specific rows.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the S3 file."
    },
    "sql": {
      "type": "string",
      "description": "The SQL query to run (use 'data' as the table name)."
    }
  },
  "required": [
    "esca_id",
    "sql"
  ]
}
```


### `esca_profile_schema`
Get column names, types, and basic stats for a Parquet/CSV file in S3.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the S3 file."
    }
  },
  "required": [
    "esca_id"
  ]
}
```


### `esca_regex_search`
Execute a Regex search against a large file in S3, returning only matching lines.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the target file."
    },
    "pattern": {
      "type": "string",
      "description": "The Regex pattern to search for."
    }
  },
  "required": [
    "esca_id",
    "pattern"
  ]
}
```


### `esca_mongo_project`
Retrieve specific fields from a large JSON document using dot-notation.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the JSON document."
    },
    "fields": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "List of fields to retrieve (e.g., ['profile.name'])."
    }
  },
  "required": [
    "esca_id",
    "fields"
  ]
}
```


### `esca_mongo_patch`
Modify an existing JSON document in-place using MongoDB commands or JSON Patch.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the document."
    },
    "patch": {
      "type": "object",
      "description": "The update command (e.g., {'$set': {'key': 'val'}}) or JSON Patch array."
    }
  },
  "required": [
    "esca_id",
    "patch"
  ]
}
```


### `esca_mongo_slice`
Retrieve a slice of a large array within a JSON document, optionally with a filter.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the document."
    },
    "field": {
      "type": "string",
      "description": "The array field to slice."
    },
    "start": {
      "type": "integer",
      "description": "Start index."
    },
    "end": {
      "type": "integer",
      "description": "End index."
    },
    "filter": {
      "type": "object",
      "description": "Optional MongoDB filter for array elements."
    }
  },
  "required": [
    "esca_id",
    "field"
  ]
}
```


### `esca_mongo_aggregate`
Perform math or aggregation on JSON data using MongoDB's pipeline.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the document."
    },
    "pipeline": {
      "type": "array",
      "items": {
        "type": "object"
      },
      "description": "The MongoDB aggregation pipeline."
    }
  },
  "required": [
    "esca_id",
    "pipeline"
  ]
}
```


### `esca_validate_json`
Validate a JSON document against a strict JSON Schema.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the document."
    },
    "schema": {
      "type": "object",
      "description": "The JSON Schema to validate against."
    }
  },
  "required": [
    "esca_id",
    "schema"
  ]
}
```


### `esca_json_to_markdown`
Convert a JSON array or document to a clean Markdown table.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The Esca ID of the document."
    },
    "fields": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "description": "Optional fields to include in the table."
    }
  },
  "required": [
    "esca_id"
  ]
}
```


### `esca_json_diff`
Compare two JSON documents and return a summary of changes.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The first document ID."
    },
    "other_id": {
      "type": "string",
      "description": "The second document ID."
    }
  },
  "required": [
    "esca_id",
    "other_id"
  ]
}
```


### `esca_copy_pointer`
Copy a read-only Esca pointer into your own project so you can modify it. Use this if you get a permissions error when trying to write.

**Input Schema:**
```json
{
  "type": "object",
  "properties": {
    "esca_id": {
      "type": "string",
      "description": "The original Esca ID to copy."
    }
  },
  "required": [
    "esca_id"
  ]
}
```
