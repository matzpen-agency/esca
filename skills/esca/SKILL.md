---
name: esca
description: Work with data too large for your context through Esca pointers. Use when a tool result is an esca_handle, when you see esca:// refs or esca_id values, when you have esca_* tools (esca_describe, esca_query, esca_peek, esca_search, esca_transform, esca_patch, esca_save), or when a task needs counts, totals, filters or joins over more data than fits in context.
---

# Esca: large data through pointers

Esca stores large payloads and gives you a **ref** (`esca://<id>`) instead of the data. Treat a ref like a
variable holding a dataframe you cannot print: you never load it whole; you ask questions about it,
derive new data from it, and pass it to tools.

Two ways you meet Esca:

- **Esca-aware tools** (for example tools behind the Jarvis MCP gateway): a large result arrives as an
  `esca_handle`, and tool arguments accept refs. You never call save yourself.
- **The Esca MCP server** (`esca-mcp`): you call `esca_save` yourself for data you will need again.

The `esca_*` tools are the same in both. See [references/TOOLS.md](references/TOOLS.md) for every tool.

You only ever see your own data. Refs of other callers or projects read as `REF_NOT_FOUND`,
the same as refs that do not exist; see [references/SECURITY.md](references/SECURITY.md).

## Read a handle first

```json
{"kind": "esca_handle", "ref": "esca://4d2…", "source_tool": "list_orders", "size_bytes": 3993778,
 "approx_tokens": 2602063, "shape": {"type": "array", "record_count": 30000,
 "hot_paths": ["$[*]", "$[*].id", "$[*].status"]}, "preview": [{"id": "ord-000000", "…": "…"}, "…(+29999 more items)"],
 "truncated": true, "expires_at": "2026-12-14T00:00:00Z", "next_steps": ["…"]}
```

- `truncated: true` means **the preview is a sample**. 30,000 records exist; you see a few.
- `shape` tells you what it is (type, record count, likely paths); `next_steps` says what fits it.
- A handle with `truncated: false` holds the complete value in `preview`.

## Decide what to do

```
Got a tool result →
  plain data, small            → use it directly
  esca_handle →
    a question about ALL records (count, sum, max, top-k, "any", "none")?
                               → esca_query (SQL over table `data`); never the preview
    need specific records?     → esca_query … WHERE … LIMIT, esca_search, or esca_peek with #<JSONPath>
    unfamiliar shape?          → esca_describe first (fields, types, distributions, records path)
    text or logs?              → esca_query over its lines (columns line_number, line) for ordered or filtered
                                 questions; esca_search to find a pattern; esca_peek to read around a line
    an object keyed by name (config, map)?
                               → esca_query with #<JSONPath> to that object: one row per entry, name in `key`
    two results to join or two versions to compare?
                               → esca_query with tables={"b": "<other ref>"} (JOIN, EXCEPT)
    another tool needs the data?
                               → pass the ref (plus #<JSONPath> for part of it) as that argument;
                                 reshape first with esca_transform if the tool wants a different shape
  esca_error → see "Recover from errors" below
Before answering → did I compute this over the full data, or did I read it off a preview? If the preview: go back.
```

## Hard rules

1. **Never** state a count, total, maximum, "all", "none" or "only" from a preview.
2. Do not try to read a large payload whole. Query it, search it, or page through a narrow path.
3. **Pass refs, not copies.** Copying values out of a preview into another tool's arguments loses data and
   costs tokens; `esca://<id>#<JSONPath>` sends exactly what you select.
4. **Derive, never mutate.** `esca_transform`, `esca_patch` and `esca_query materialize=true` return a *new* ref;
   the original never changes, so parallel calls and retries are safe.
5. Run `esca_describe` before writing SQL against unfamiliar data. The table is always `data`; quote unusual
   column names with double quotes.
6. Do not repeat an identical failing call. Read the error code and change the request.
7. On `REF_EXPIRED`, produce the data again (call the tool that returned the handle); do not guess.
8. Never echo secrets or personal data from stored payloads; summarize instead.

## Paths and refs

`esca://<id>#<JSONPath>` selects part of the data. Supported: `$`, `.name`, `['name']`, `[n]` (negative ok),
`[*]`, `[start:end]`, and filters `[?(@.field <op> literal)]` with `== != < <= > >=`.

**Filters apply per element.** `$.orders[?(@.total > 100)].id` is the ids of matching orders. A selector
*after* a filter applies to each match, not to the list: `$.orders[?(@.x == 1)][0:5]` selects nothing.
To keep the first 5 matches, use `esca_query … LIMIT 5` or `esca_transform`. More in
[references/PATHS-AND-REFS.md](references/PATHS-AND-REFS.md).

## Recover from errors

Errors are `{"kind": "esca_error", "code": …, "message": …, "retryable": …}`. The full table is in
[references/ERRORS.md](references/ERRORS.md); the common ones:

| Code | Do this |
|---|---|
| `PATH_NO_MATCH`, `INVALID_PATH` | Check the structure with `esca_describe`, fix the path |
| `RESOLVED_SCHEMA_MISMATCH` | The data does not fit the argument: reshape with `esca_transform`, pass the new ref |
| `RESOLVED_TOO_LARGE`, `RESULT_TOO_LARGE` | Send or ask for less: narrower path, `LIMIT`/`OFFSET` batches, smaller pages |
| `INVALID_SQL` | One `SELECT` over `data`; check column names with `esca_describe` |
| `REF_EXPIRED` | Call the producing tool again |
| `REF_NOT_FOUND` | Use a ref you actually received; refs of other callers and projects are not visible |

## More

- [references/TOOLS.md](references/TOOLS.md): each `esca_*` tool, when to use it, arguments, limits.
- [references/COOKBOOK.md](references/COOKBOOK.md): worked recipes for JSON arrays, nested JSON, CSV, logs.
- [references/ANTI-PATTERNS.md](references/ANTI-PATTERNS.md): mistakes agents make, and the fix.
- [references/REFS-AS-INPUTS.md](references/REFS-AS-INPUTS.md): passing stored data to other tools, and what can fail.
- [references/SECURITY.md](references/SECURITY.md): caller scopes, what never to echo, what not to save.
- [examples/](examples/): annotated transcripts covering aggregate, logs, nested config, passing a ref, and error recovery.
- [condensed/](condensed/): the short versions servers send as instructions.
