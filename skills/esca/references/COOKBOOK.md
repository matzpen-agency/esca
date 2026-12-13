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

1. `esca_describe` shows `top_level_keys` and, if any, the main `records_path`.
2. Walk down with `esca_peek`: `esca://X#$.environments` lists the environments as `{name: value}` entries.
3. `esca_peek ref="esca://X#$.environments.prod.services"` pages the services as `{service_name: config}`
   entries. Check each one's `http.timeout_ms` and `http.retries` across all pages (`next_cursor`).
4. Objects keyed by name keep their names only in `esca_peek` entries. JMESPath (`esca_transform`) and
   `[*]` / `.*` paths return the values *without* the keys, so don't use them when you need the names.

## CSV metrics

"Which endpoint has the highest median latency?"

`esca_query ref sql="SELECT endpoint, median(latency_ms) AS m FROM data GROUP BY 1 ORDER BY m DESC LIMIT 3"`

Column types are inferred from every row; use `esca_describe` to see them.

## Logs and plain text

"First ERROR after the deploy finished?"

1. `esca_search ref pattern="deploy finished"` → location `line 30001`.
2. `esca_search ref pattern=" ERROR " max_matches=100` → take the first match with a line number after 30001;
   if the first page ends before it, `esca_peek ref cursor=30000 limit=200` and read on.

## Handing data to a sub-agent

Give it the ref and a one-line description of the shape, not the data. It can describe and query by itself.
