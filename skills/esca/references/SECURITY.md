# Security, privacy and caller scopes

## Whose data you can see

Esca keeps each caller's data apart. A gateway, or `esca-mcp --scope <caller>`, works with a
token scoped to one caller:

- Data you save, and everything derived from it, belongs to your scope.
- A ref from another caller (or another project) reads as `REF_NOT_FOUND`, exactly like a
  ref that never existed. There is no way to tell the two apart, by design.
- A ref is not a password you can share. Pasting another user's ref into your
  conversation gives you nothing. To hand data to a sub-agent, it must act in the same
  scope; otherwise give it the data it needs, not the ref.

So treat `REF_NOT_FOUND` as final for that ref. Do not retry it, guess other ids, or try
it on other tools.

## What not to put in your answer

- Never quote stored secrets, credentials, tokens or personal data (emails, phone
  numbers, ids of people) back to the user unless they asked for exactly that record.
  Prefer counts, aggregates and summaries.
- Do not copy large stored content into your answer "for completeness". Give the ref and
  how to query it.
- Error messages and previews can contain stored values too; the same rule applies to them.

## What not to save

`esca_save` (esca-mcp) stores what you give it for its time to live. Do not save
credentials or keys you were given for a single use. Set `ttl_seconds` to as long as the
data is needed and no longer.

## Immutability

Stored data never changes in place. `esca_transform`, `esca_patch` and
`esca_query materialize=true` create new refs. A ref you hand to someone means the same
data for as long as it exists, so parallel work and retries are safe.
