# Example: drilling into nested JSON

**User:** Which production services have no retries and a timeout of at least 30 seconds?

```text
→ get_config()
← {"kind": "esca_handle", "ref": "esca://c07a…", "shape": {"type": "object", "hot_paths": []}, "preview": {"version": 3, "environments": {"prod": {"services": {"auth": {…}, "…": "…"}}}}, "truncated": true}
→ esca_describe(ref="esca://c07a…")
← {"type": "object", "top_level_keys": ["version", "environments"], "records_path": null, …}
```
*The services are an object keyed by name, not an array. A `#path` to that object makes each
entry a row, with its name in `key`.*

```text
→ esca_query(ref="esca://c07a…#$.environments.prod.services", sql="SELECT key FROM data WHERE http.retries = 0 AND http.timeout_ms >= 30000 ORDER BY key")
← {"columns": ["key"], "rows": [["billing"], ["search"]], "truncated": false}
```

**Answer:** billing and search.

*If the whole config had fitted in your context (the client announces its window), it would
have arrived inline instead of as a handle. Then just read it.*
