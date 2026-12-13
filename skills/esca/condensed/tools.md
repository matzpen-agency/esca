Large tool results arrive as an esca_handle instead of data: its "ref" (esca://<id>) points to the full data.
1. The preview is partial. Never derive counts, totals, maxima, "all" or "none" from it: use esca_query (SQL over table `data`).
2. Unfamiliar data: esca_describe first, then esca_query. esca_search finds text or values; esca_peek reads a few items.
3. To give stored data to another tool, pass the ref as the argument, not copied values: esca://<id> or esca://<id>#$.orders[*].id.
4. Need another shape? esca_transform (JMESPath) or esca_query with materialize=true returns a new ref. Data never changes in place.
5. JSONPath filters apply per element: $.orders[?(@.total > 100)].id.
6. Errors are typed esca_error codes. PATH_NO_MATCH/INVALID_PATH: fix the path (see esca_describe). REF_EXPIRED: call the producing tool again. RESOLVED_TOO_LARGE: send less per call. RESOLVED_SCHEMA_MISMATCH: reshape with esca_transform. Never repeat an identical failing call.
