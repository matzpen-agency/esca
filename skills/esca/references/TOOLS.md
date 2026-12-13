# esca_* tools

All take a `ref` (`esca://<id>`, some also accept `#<JSONPath>`), work on every storage tier, and return
bounded results. Failures are `esca_error`s (see [ERRORS.md](ERRORS.md)).

| Tool | Use it to | Key arguments | Returns |
|---|---|---|---|
| `esca_describe` | Learn the shape before anything else | `ref` (no path) | `type`, `size_bytes`, `records_path`, `record_count`, per-field `types`, `null_fraction`, `distinct`, `top_values`, `min`/`max` |
| `esca_query` | Answer questions over **all** records | `ref` (`#path` picks the records array), `sql`, `max_rows` ≤ 200, `materialize` | `columns`, `rows`, `truncated`; with `materialize=true` a new ref |
| `esca_peek` | Read a few items in order | `ref` (`#path` reads inside), `cursor`, `limit` ≤ 200, `max_tokens` ≤ 4000 | `items`, `next_cursor` (null at the end), `total` |
| `esca_search` | Find text or values | `ref`, `pattern` (RE2 regex), `max_matches` ≤ 100 | `matches` (`location`: JSONPath or `line N`, `value`), `total_matches`, `truncated` |
| `esca_transform` | Build the exact data another tool needs | `ref` (no path), `expression` (JMESPath) | a new ref (handle) |
| `esca_patch` | Change a document, as a new version | `ref` (no path), `operations` (RFC 6902) | a new ref (handle) |
| `esca_save` *(esca-mcp only)* | Store a large payload yourself (in your caller scope when the server runs with `--scope`) | `data`, `content_type`, `ttl_seconds` | `ref`, `size_bytes`, `expires_at` |

## esca_query details

- DuckDB SQL, exactly one read-only `SELECT`/`WITH` statement. The table is always `data`.
- JSON: `data` is the top-level array, or the largest array under a top-level object (`records_path` in
  `esca_describe`). Use `#<JSONPath>` on the ref to pick another array: `esca://<id>#$.customers`.
- An **object** at the path (e.g. services keyed by name) becomes one row per entry, with the entry's name
  in column `key` (`_key` if the entries have their own `key` field):
  `esca_query ref="esca://<id>#$.environments.prod.services" sql="SELECT key FROM data WHERE http.retries = 0"`.
- CSV: one row per line, column types inferred from every row.
- Text and logs: one row per line, columns `line_number` and `line`.
- Nested objects are struct columns: `SELECT customer.city FROM data`.
- Rows stop at `max_rows` and at a token budget; `truncated: true` means more rows exist. Aggregate further,
  or `materialize=true` to keep every row as a new ref and page through it with `esca_peek`.
- No files, URLs, extensions or settings are reachable from SQL.

## esca_transform details

JMESPath over the whole document. Examples:
- ids of open orders: `[?status=='open'].id`
- reshape: `[?total > \`500\`].{id: id, total: total}`
- from an object: `customers[?tier=='vip'].email`

Numbers inside JMESPath filters use backticks: `` [?age_days > `100`] ``.
