# Example: recovering from typed errors

**User:** Using esca://51aa…, how many gold-tier customers are there?

```text
→ esca_query(ref="esca://51aa…#$.clients", sql="SELECT count(*) FROM data WHERE tier = 'gold'")
✗ {"kind": "esca_error", "code": "PATH_NO_MATCH", "message": "$.clients matches nothing …", "retryable": true}
```
*`retryable: true` means a corrected call can work. The same call will not.*

```text
→ esca_describe(ref="esca://51aa…")
← {"type": "object", "top_level_keys": ["page", "customers"], "records_path": "$.customers", "record_count": 8000, …}
→ esca_query(ref="esca://51aa…", sql="SELECT count(*) FROM data WHERE tier = 'gold'")
← {"rows": [[1612]]}
```
*Without a `#path`, `data` is the largest array (`records_path`), which here is the customers.*

**Answer:** 1,612.

| If instead you got | Do |
|---|---|
| `INVALID_SQL` (unknown column) | `esca_describe`, and use the field names it lists |
| `REF_EXPIRED` | Call the tool that produced the data again, and use its new ref |
| `REF_NOT_FOUND` | Stop: the ref is not yours or no longer exists. Do not guess others |
| `RESULT_TOO_LARGE` | Aggregate in SQL, or narrow the path, instead of fetching rows |
