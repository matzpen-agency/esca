# Anti-patterns

| Don't | Why it fails | Do instead |
|---|---|---|
| Count, sum or "find all" in the `preview` | The preview is a few items out of thousands; the answer is wrong with confidence | `esca_query` over `data` |
| Page through 30,000 records with `esca_peek` to compute something | Hundreds of calls, a full context, and arithmetic errors | One `esca_query` |
| Copy ids out of a preview into `close_orders` | Acts on a sample, silently skipping the rest | Pass `esca://<id>#$[*].id`, or `esca_transform` then the new ref |
| Retry the exact call that returned an `esca_error` | Same input, same error, wasted turns | Read the code; fix the path, shape or size |
| `$.orders[?(@.status=='open')][0:5]` to get 5 matches | Selectors after a filter apply per element: selects nothing | `esca_query … LIMIT 5` |
| `esca_patch` to "edit" data another tool produced, then reuse the old ref | The original never changes; the old ref still has the old data | Use the new ref `esca_patch` returns |
| Guess column names in SQL | `INVALID_SQL` | `esca_describe` first |
| Load a whole payload "just to look" | Floods the context | `esca_describe`, then `esca_peek` with `limit` |
| Quote stored secrets or personal data back to the user | Leaks data the user did not ask to see | Summarize; report counts, not contents |
