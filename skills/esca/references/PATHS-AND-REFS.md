# Paths and refs

## Ref format

`esca://<id>` is the whole payload; `esca://<id>#<JSONPath>` is part of it. The id is a lowercase UUID;
the path starts with `$`.

## Supported JSONPath (a strict subset; anything else is `INVALID_PATH`)

| Syntax | Meaning |
|---|---|
| `$` | the whole document |
| `.name`, `['name']`, `["name"]` | an object member |
| `[3]`, `[-1]` | an array element (negative counts from the end) |
| `[*]`, `.*` | every element / member |
| `[2:5]`, `[:10]` | a slice |
| `[?(@.field op literal)]` | elements whose field compares true; `op` is `== != < <= > >=`, the literal a number, `'string'`, `true`, `false` or `null`; `@.a.b` reaches nested fields |

Not supported: recursive descent (`..`), `&&`/`||` in filters, functions. Use `esca_query` or `esca_transform`.

## Definite vs. many

A path with only names and indexes (`$.config.timeout`) selects **one value** and fails with `PATH_NO_MATCH`
when it is missing. A path with `*`, a slice or a filter selects **a list of matches** (possibly empty).

## Filters apply per element

Each selector applies to every node the previous one selected:

- `$.orders[?(@.status == 'open')].id`: the ids of open orders.
- `$.orders[?(@.status == 'open')][0:5]`: **nothing**. The slice applies to each matching order (an
  object), not to the list of matches. For "the first 5 open orders" use
  `esca_query ref sql="SELECT * FROM data WHERE status = 'open' LIMIT 5"`, or
  `esca_transform expression="[?status=='open'] | [:5]"`.
- Two conditions: `esca_transform expression="[?status=='pending' && age_days > \`100\`].id"`, then pass the new ref.

## Passing refs into tools

When a tool argument accepts refs (its schema shows `anyOf: [<type>, esca:// string]`), the gateway replaces
the ref with the selected data before calling the tool, and validates it against the argument's schema.
Nothing is coerced: if the tool wants a list of ids and the ref selects whole objects, you get
`RESOLVED_SCHEMA_MISMATCH`; select `[*].id` or transform first.
