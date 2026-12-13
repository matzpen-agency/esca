Keep large data in Esca instead of your context. esca_save stores a payload and returns its ref (esca://<id>).
1. The preview is partial. Never derive counts, totals, maxima, "all" or "none" from it: use esca_query (SQL over table `data`).
2. Unfamiliar data: esca_describe first, then esca_query. esca_search finds text or values; esca_peek reads a few items.
3. Save any result you will need again that is larger than ~2,000 tokens, and work with its ref. Hand refs, not data, to sub-agents.
4. Need another shape? esca_transform (JMESPath) or esca_query with materialize=true returns a new ref. Data never changes in place.
5. JSONPath filters apply per element: $.orders[?(@.total > 100)].id.
6. Errors are typed esca_error codes. PATH_NO_MATCH/INVALID_PATH: fix the path (see esca_describe). REF_EXPIRED: produce the data again. RESULT_TOO_LARGE: ask for less (narrower path, LIMIT, smaller pages). Never repeat an identical failing call.
