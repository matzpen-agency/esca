# Example: passing data to another tool by reference

**User:** Close every pending order older than 100 days.

```text
→ list_orders()
← {"kind": "esca_handle", "ref": "esca://4d2e…", "shape": {"record_count": 30000, …}, …}
→ esca_query(ref="esca://4d2e…", sql="SELECT count(*) FROM data WHERE status = 'pending' AND age_days > 100")
← {"rows": [[933]]}
```
*933 ids must reach `close_orders`. Do not copy them: pass a ref with a filter path. Chain
filters to combine conditions; the path subset has no `&&`. The gateway resolves the ref
and checks it against `order_ids: array of string`.*

```text
→ close_orders(order_ids="esca://4d2e…#$[?(@.status == 'pending')][?(@.age_days > 100)].id")
← {"closed": 933}
```

**Answer:** closed 933 orders.

The count from the query confirms the tool acted on all of them.

**If the tool needed a different shape**, for example objects `{id, reason}`, reshape the data first:

```text
→ esca_transform(ref="esca://4d2e…", expression="[?status=='pending' && age_days > `100`].{id: id, reason: 'stale'}")
← {"kind": "esca_handle", "ref": "esca://71fe…", "shape": {"record_count": 933, …}, …}
→ close_orders(orders="esca://71fe…")
```

**Wrong way:** reading ids page by page with `esca_peek` and pasting them into
`close_orders` calls. That is slow, costs context, and silently misses ids when a page is
skipped. It was the most common wrong answer in our benchmark.
