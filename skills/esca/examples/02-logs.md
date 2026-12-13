# Example: finding a line in logs

**User:** What is the request id of the first ERROR after the deploy finished?

```text
→ get_logs()
← {"kind": "esca_handle", "ref": "esca://9b1c…", "content_type": "text/plain",
   "shape": {"type": "string"}, "preview": "2026-12-13T00:00:00Z INFO request_id=… \n…", "truncated": true,
   "next_steps": ["…", "Search the full text with esca_search, or page through it with esca_peek."]}
```
*The question is about order ("first … after"), so SQL over lines is the best fit. Text is a
table `data(line_number, line)`.*

```text
→ esca_query(ref="esca://9b1c…", sql="SELECT line FROM data WHERE line LIKE '% ERROR %' AND line_number > (SELECT min(line_number) FROM data WHERE line LIKE '%deploy finished%') ORDER BY line_number LIMIT 1")
← {"columns": ["line"], "rows": [["2026-12-13T09:41:07Z ERROR request_id=req-04242 upstream timeout"]]}
```

**Answer:** `req-04242`.

**Wrong way:** `esca_search` for "ERROR", then paging back and forth with `esca_peek` to
work out the order. That took 15–28 calls in our benchmark.
