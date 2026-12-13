# Example: a question about all records (Esca-aware tools)

**User:** How many open orders in the north region have a total over 500?

```text
→ list_orders()
← {"kind": "esca_handle", "ref": "esca://4d2e…", "approx_tokens": 2602063,
   "shape": {"type": "array", "record_count": 30000, "hot_paths": ["$[*]", "$[*].status", "$[*].region", "$[*].total"]},
   "preview": [{"id": "ord-000000", "status": "open", "region": "north", "total": 112.4}, "…(+29999 more items)"],
   "truncated": true, "next_steps": ["… never derive counts … from it", "Count, aggregate or filter all 30000 records with esca_query (table `data`)."]}
```
*`truncated: true`: the preview is 1 of 30,000 records. The question is about all of them,
so it goes to SQL. The field names are already in `hot_paths`, so there is no need to describe first.*

```text
→ esca_query(ref="esca://4d2e…", sql="SELECT count(*) AS n FROM data WHERE status = 'open' AND region = 'north' AND total > 500")
← {"columns": ["n"], "rows": [[1874]], "truncated": false}
```

**Answer:** 1,874.

Two calls, and the context never held more than the handle.

**Wrong way:** counting the matches in the preview gives 0 or 1, stated confidently.
