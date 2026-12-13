# Cookbook

## A big JSON array: answer a question over every record

"How many open orders in the north are over 500?"

1. `list_orders` → `esca_handle` (record_count 30000). Do not count the preview.
2. `esca_describe ref` → fields `status` (open/closed/pending), `region`, `total` (number).
3. `esca_query ref sql="SELECT count(*) FROM data WHERE status='open' AND region='north' AND total > 500"`
4. Answer with the number from `rows`.

## A big JSON array: act on a subset

"Close every pending order older than 100 days."

1. `list_orders` → handle `esca://A`.
2. `esca_transform ref=esca://A expression="[?status=='pending' && age_days > \`100\`].id"` → handle `esca://B`
   (check `shape.record_count` is plausible).
3. `close_orders order_ids="esca://B"`. The tool receives exactly those ids.
4. If it fails with `RESOLVED_TOO_LARGE`: materialize batches with
   `esca_query ref=esca://A sql="SELECT id FROM data WHERE … ORDER BY id LIMIT 500 OFFSET 0" materialize=true`
   and call the tool once per batch ref (`#$[*].id`).

## Nested JSON (configs, documents)

"Which prod services have a timeout of at least 45000 ms and no retries?"

1. `esca_describe` shows `top_level_keys`; `esca_peek ref="esca://X#$.environments"` shows the next level.
2. The services are an object keyed by name, so query it as rows, one per service:
   `esca_query ref="esca://X#$.environments.prod.services" sql="SELECT key FROM data WHERE http.timeout_ms >= 45000 AND http.retries = 0"`
3. Nested fields are struct columns (`http.timeout_ms`). JMESPath (`esca_transform`) and `[*]`/`.*` paths
   drop the names of keyed objects, so use `esca_query` (column `key`) or `esca_peek` entries when you need them.

## CSV metrics

"Which endpoint has the highest median latency?"

`esca_query ref sql="SELECT endpoint, median(latency_ms) AS m FROM data GROUP BY 1 ORDER BY m DESC LIMIT 3"`

Column types are inferred from every row; use `esca_describe` to see them.

## Logs and plain text

"First ERROR after the deploy finished?"

Text is a table of lines, so ask for exactly that row:

```sql
SELECT line_number, line FROM data
WHERE line LIKE '% ERROR %'
  AND line_number > (SELECT min(line_number) FROM data WHERE line LIKE '%deploy finished%')
ORDER BY line_number LIMIT 1
```

`esca_search` is for finding a pattern anywhere; `esca_peek` with a `cursor` reads around a line. Don't page
through thousands of lines to find an ordered first match.

## Handing data to a sub-agent

Give it the ref and a one-line description of the shape, not the data. It can describe and query by itself.
