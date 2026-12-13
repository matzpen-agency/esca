# Errors

Every failure is `{"kind": "esca_error", "code": "...", "message": "...", "retryable": true|false}` and arrives
as a tool error. `retryable: true` means a *corrected* request can succeed; it never means "send the same
call again".

| Code | Cause | Recovery |
|---|---|---|
| `REF_NOT_FOUND` | Unknown id, deleted data, or another caller's or project's data (indistinguishable on purpose) | Use a ref you received in this session |
| `REF_EXPIRED` | The data is past its TTL | Call the tool that produced it again; use the new ref |
| `PATH_NO_MATCH` | A valid path that selects nothing (or a definite path that is missing) | `esca_describe`, then fix the path |
| `INVALID_PATH` | Syntax outside the supported subset (e.g. `..`, `&&`) | Rewrite with the subset, or use `esca_query` / `esca_transform` |
| `RESOLVED_SCHEMA_MISMATCH` | The data a ref selects does not fit the tool argument's schema | Select the right field (`[*].id`) or reshape with `esca_transform` |
| `RESOLVED_TOO_LARGE` | A ref selects more than one tool call may carry | Smaller batches: `esca_query … LIMIT n OFFSET m` with `materialize=true`, one call per batch |
| `RESULT_TOO_LARGE` | A page or value exceeds the response limit | Narrower path, smaller `limit`, or aggregate in SQL |
| `INVALID_SQL` | Not exactly one `SELECT` over `data`, unknown column, syntax error | Check columns with `esca_describe` |
| `QUERY_TIMEOUT` | The query ran too long | Filter earlier, avoid self-joins, aggregate |
| `INVALID_EXPRESSION` | Bad JMESPath or JSON Patch | Fix the expression (numbers in JMESPath filters use backticks) |
| `INVALID_ARGUMENT` | An argument is out of range or not allowed (e.g. `#path` where the tool needs the whole data) | Follow the message |
| `UNSUPPORTED_CONTENT_TYPE` | The operation does not apply to this kind of data (e.g. a `#path` on plain text, anything on binary) | Query text as lines without a path; pass binary refs to tools that accept files |
| `ESCA_UNAVAILABLE` | Storage is temporarily down | Retry later, or narrow the original request so its result fits inline |

## When storage is unavailable

A tool whose result was too large and could not be stored returns
`{"truncated": true, "esca_unavailable": true, "preview": …, "message": …}`. The preview is partial: do not
answer from it. Narrow the request (filters, pagination) so the result fits, or retry later.
