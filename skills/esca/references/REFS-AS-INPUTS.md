# Refs as tool inputs (Esca-aware tools)

With Esca-aware tools (such as those behind the Jarvis MCP gateway), stored data flows
from one tool into another without passing through your context.

## Which arguments accept a ref

An argument accepts a ref when its schema says so: `anyOf` with a string described as
"an esca:// reference". By default these are the top-level array and object arguments.
Anywhere else, an `esca://…` string is passed through as plain text.

## What to pass

| You want the tool to get | Pass |
|---|---|
| The whole stored value | `esca://<id>` |
| One field of every record | `esca://<id>#$[*].id` (or `#$.orders[*].id`) |
| The records that match | `esca://<id>#$[?(@.status == 'pending')].id` |
| A different shape (renamed fields, joined, computed) | `esca_transform` or `esca_query materialize=true` first, then pass the **new** ref |

The gateway resolves the ref, checks the result against the argument's schema *strictly*
(no conversions), and calls the tool only if it fits.

## When it fails

Failures are typed `esca_error`s, and the tool is **not** called.

| Code | Meaning | Do |
|---|---|---|
| `RESOLVED_SCHEMA_MISMATCH` | The data does not fit the argument (e.g. whole records where ids are expected) | Select the right field, or `esca_transform` into the expected shape |
| `RESOLVED_TOO_LARGE` | The selection is too big for one call | Call the tool in batches: `esca_query … LIMIT n OFFSET m` with `materialize=true`, one ref per batch |
| `PATH_NO_MATCH` / `INVALID_PATH` | The path selects nothing, or is outside the supported subset | `esca_describe`, then fix the path |
| `REF_NOT_FOUND` / `REF_EXPIRED` | The ref is unknown or not yours / past its time to live | Use a ref you received; call the producing tool again |

A filter that matches nothing gives an empty list, which is valid. Check with `esca_query`
first if an empty call would be harmful.

## The first call

Any tool, including the very first one you call, may return an `esca_handle` instead of
data. You need no prior context: the handle describes itself (`shape`, `record_count`,
`next_steps`).

With some clients, the `esca_*` tools only appear after the first handle arrives. That
handle also carries this guide in its `guide` field.
