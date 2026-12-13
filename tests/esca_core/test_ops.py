"""Tier-independent operations over stored payloads: correctness, bounds and safety."""
import copy
import json
import time

import pytest

from esca_core.ops import documents
from esca_core.ops import jsonpath
from esca_core.ops.documents import OpError, load

ORDERS = [
    {"id": f"o-{i}", "status": "open" if i % 3 else "closed", "total": float(i), "region": ["north", "south"][i % 2], "customer": {"city": "Haifa" if i % 5 else "Eilat"}}
    for i in range(1000)
]
ORDERS[999]["late_field"] = "only here"  # first appears after DuckDB's default sample size would apply
DOC = load(json.dumps({"page": 1, "orders": ORDERS}).encode(), "application/json")
LOG = load("\n".join(f"10:00:{i:02d} {'ERROR' if i == 42 else 'INFO'} request {i}" for i in range(60)).encode(), "text/plain")
CSV = load(b"sku,qty\nA-1,3\nB-2,5\nA-3,1\n", "text/csv")


# ── jsonpath ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "path, expected",
    [
        ("$.page", 1),
        ("$['page']", 1),
        ('$["orders"][0].id', "o-0"),
        ("$.orders[-1].id", "o-999"),
        ("$.orders[0:2].id", ["o-0", "o-1"]),
        ("$.orders[?(@.total >= 998)].id", ["o-998", "o-999"]),
        # Standard JSONPath: a selector after a filter applies to each match, not to the list of matches.
        ("$.orders[?(@.customer.city == 'Eilat')][0:2].id", []),
        ('$.orders[?(@.status != "open")].id', [o["id"] for o in ORDERS if o["status"] != "open"]),
        ("$.orders[?(@.missing == null)][0:1].id", []),
    ],
)
def test_jsonpath_subset(path, expected):
    assert jsonpath.select(DOC.value, path) == expected


def test_filter_comparisons_across_types_never_match():
    assert jsonpath.select([{"v": "10"}, {"v": 10}, {"v": True}], "$[?(@.v > 5)]") == [{"v": 10}]


@pytest.mark.parametrize("path", ["orders", "$..id", "$.orders[?(@.total > 1 && @.total < 3)]", "$.a b", "$" + ".a" * 300])
def test_unsupported_paths_are_rejected(path):
    with pytest.raises(jsonpath.JSONPathError):
        jsonpath.select(DOC.value, path)


def test_definite_path_that_misses_raises():
    with pytest.raises(jsonpath.PathNoMatch):
        jsonpath.select(DOC.value, "$.orders[5000]")


# ── load / select ─────────────────────────────────────────────────────────────

def test_load_kinds():
    assert (DOC.kind, LOG.kind, CSV.kind) == ("json", "text", "csv")
    assert CSV.value[1] == {"sku": "B-2", "qty": "5"}
    assert load(b'{"a":1}\n{"a":2}\n', "application/x-ndjson").value == [{"a": 1}, {"a": 2}]
    assert load(b"not json", "application/json").kind == "text"
    with pytest.raises(OpError) as exc:
        load(b"\x89PNG", "image/png")
    assert exc.value.code == "UNSUPPORTED_CONTENT_TYPE"


def test_select_errors_are_typed():
    for path, code in [("$.nope", "PATH_NO_MATCH"), ("$..x", "INVALID_PATH")]:
        with pytest.raises(OpError) as exc:
            documents.select(DOC, path)
        assert exc.value.code == code
    with pytest.raises(OpError) as exc:
        documents.select(DOC, "$.orders", max_bytes=1000)
    assert exc.value.code == "RESULT_TOO_LARGE" and exc.value.status == 413


# ── describe ──────────────────────────────────────────────────────────────────

def test_describe_records():
    described = documents.describe(DOC)
    assert (described["type"], described["records_path"], described["record_count"]) == ("object", "$.orders", 1000)
    assert described["top_level_keys"] == ["page", "orders"]
    status = described["fields"]["status"]
    assert status["types"] == {"string": 1000} and status["distinct"] == 2
    assert dict((v, c) for v, c in status["top_values"]) == {"open": 666, "closed": 334}
    assert (described["fields"]["total"]["min"], described["fields"]["total"]["max"]) == (0.0, 999.0)
    assert described["fields"]["late_field"]["null_fraction"] == 0.999


def test_describe_text():
    described = documents.describe(LOG)
    assert (described["type"], described["line_count"]) == ("text", 60)


# ── peek ──────────────────────────────────────────────────────────────────────

def test_peek_pages_until_done():
    seen, cursor = [], 0
    while cursor is not None:
        page = documents.peek(DOC, "$.orders", cursor=cursor, limit=300, max_bytes=20_000)
        assert len(json.dumps(page["items"], separators=(",", ":"))) <= 20_000
        seen += [item["id"] for item in page["items"]]
        cursor = page["next_cursor"]
    assert seen == [order["id"] for order in ORDERS]


def test_peek_text_lines():
    assert documents.peek(LOG, cursor=40, limit=3)["items"][2] == "10:00:42 ERROR request 42"


def test_peek_summarizes_an_item_too_large_for_any_page():
    # Agents used to retry a refused peek until they gave up; now the page always advances.
    config = {"version": 3, "environments": {env: {"services": {f"svc-{i}": {"x": "y" * 50} for i in range(400)}} for env in ("dev", "prod")}}
    document = load(json.dumps(config).encode(), "application/json")
    first = documents.peek(document, max_bytes=4000)
    assert first["items"] == [{"version": 3}] and first["next_cursor"] == 1
    second = documents.peek(document, cursor=1, max_bytes=4000)
    summary = second["items"][0]["environments"]["$summary"]
    assert summary["path"] == "$.environments" and summary["keys"] == ["dev", "prod"] and summary["type"] == "object"
    assert second["summarized"] == [1] and second["next_cursor"] is None
    assert documents.peek(document, path=summary["path"] + ".prod.services", limit=2, max_bytes=4000)["items"][0] == {"svc-0": {"x": "y" * 50}}


@pytest.mark.parametrize("max_bytes", [100, 300, 4000])
def test_summaries_always_fit_the_page(max_bytes):
    wide = {f"key-{'k' * 80}-{i}": "v" * 200 for i in range(100)}
    for document, path in [
        (load(json.dumps(["x" * 5000]).encode(), "application/json"), None),
        (load(json.dumps({"big": wide}).encode(), "application/json"), None),
        (load(("a" * 10_000 + "\nshort").encode(), "text/plain"), None),
    ]:
        page = documents.peek(document, path=path, max_bytes=max_bytes)
        assert len(json.dumps(page["items"], ensure_ascii=False, separators=(",", ":"))) <= max_bytes
        assert page["summarized"] == [0] and page["items"]


def test_items_that_fit_are_never_summarized():
    page = documents.peek(load(json.dumps([{"a": 1}, "x" * 500]).encode(), "application/json"), max_bytes=4000)
    assert "summarized" not in page and page["items"][1] == "x" * 500


# ── sql over several documents ─────────────────────────────────────────────────

def test_sql_can_join_and_compare_further_tables():
    before = load(json.dumps([{"id": i, "v": i} for i in range(10)]).encode(), "application/json")
    after = load(json.dumps({"rows": [{"id": i, "v": i * (i != 3)} for i in range(2, 12)]}).encode(), "application/json")
    removed_or_changed = documents.sql(before, "SELECT * FROM data EXCEPT SELECT * FROM b ORDER BY id", tables={"b": (after, None)})
    assert removed_or_changed["rows"] == [[0, 0], [1, 1], [3, 3]]
    joined = documents.sql(before, "SELECT count(*) FROM data JOIN b USING (id)", tables={"b": (after, "$.rows")})
    assert joined["rows"] == [[8]]
    logs_as_table = documents.sql(before, "SELECT count(*) FROM logs", tables={"logs": (LOG, None)})
    assert logs_as_table["rows"][0][0] == len(LOG.value.splitlines())


@pytest.mark.parametrize("tables", [{"data": None}, {"B": None}, {"x;drop": None}, {f"t{i}": None for i in range(5)}])
def test_further_table_names_are_validated(tables):
    other = load(b"[1]", "application/json")
    with pytest.raises(OpError) as error:
        documents.sql(DOC, "SELECT 1", tables={name: (other, None) for name in tables})
    assert error.value.code == "INVALID_ARGUMENT"


def test_further_tables_cannot_reach_files_either():
    other = load(b'[{"a": 1}]', "application/json")
    with pytest.raises(OpError) as error:
        documents.sql(DOC, "SELECT * FROM read_csv_auto('/etc/passwd')", tables={"b": (other, None)})
    assert error.value.code == "INVALID_SQL"


def test_derive_with_tables_only_for_sql():
    other = load(b'[{"a": 1}]', "application/json")
    with pytest.raises(OpError):
        documents.derive(DOC, "jmespath", "@", tables={"b": (other, None)})


# ── find ──────────────────────────────────────────────────────────────────────

def test_find_in_text_and_json():
    hit = documents.find(LOG, r"ERROR request \d+")
    assert hit["matches"] == [{"location": "line 43", "value": "10:00:42 ERROR request 42"}]
    assert documents.find(DOC, "^Eilat$", max_matches=2) == {
        "matches": [{"location": "$.orders[0].customer.city", "value": "Eilat"}, {"location": "$.orders[5].customer.city", "value": "Eilat"}],
        "total_matches": 200,
        "truncated": True,
    }


def test_find_resists_catastrophic_backtracking():
    evil = load(json.dumps(["a" * 50_000 + "!"]).encode(), "application/json")
    started = time.monotonic()
    documents.find(evil, "(a+)+$")
    assert time.monotonic() - started < 5


# ── sql ───────────────────────────────────────────────────────────────────────

def test_sql_over_json_records():
    result = documents.sql(DOC, "SELECT region, count(*) AS n, sum(total) AS s FROM data WHERE status = 'open' GROUP BY 1 ORDER BY 1")
    assert result["records_path"] == "$.orders"
    assert result["columns"] == ["region", "n", "s"]
    expected = {}
    for order in ORDERS:
        if order["status"] == "open":
            n, total = expected.get(order["region"], (0, 0.0))
            expected[order["region"]] = (n + 1, total + order["total"])
    assert result["rows"] == [[region, n, total] for region, (n, total) in sorted(expected.items())]


def test_sql_sees_fields_that_appear_late():
    assert documents.sql(DOC, "SELECT count(late_field) FROM data")["rows"] == [[1]]


def test_sql_over_csv_with_types():
    assert documents.sql(CSV, "SELECT sum(qty) FROM data WHERE sku LIKE 'A-%'")["rows"] == [[4]]


def test_sql_bounds_rows_and_bytes():
    assert len(documents.sql(DOC, "SELECT id FROM data", max_rows=10)["rows"]) == 10
    assert documents.sql(DOC, "SELECT id FROM data", max_rows=10)["truncated"] is True
    bounded = documents.sql(DOC, "SELECT * FROM data", max_rows=1000, max_bytes=5_000)
    assert len(json.dumps({"columns": bounded["columns"], "rows": bounded["rows"]}, separators=(",", ":"))) <= 5_000
    assert bounded["truncated"] is True


@pytest.mark.parametrize(
    "statement",
    [
        "SELECT * FROM read_csv_auto('/etc/passwd')",
        "SELECT * FROM read_text('/etc/hosts')",
        "SELECT * FROM 'https://example.com/x.csv'",
        "COPY data TO '/tmp/out.csv'",
        "ATTACH '/tmp/x.db' AS x",
        "SET enable_external_access=true",
        "INSTALL httpfs",
        "SELECT 1; SELECT 2",
        "DROP TABLE data",
        "CREATE TABLE t AS SELECT 1",
    ],
)
def test_sql_cannot_escape_its_table(statement):
    with pytest.raises(OpError) as exc:
        documents.sql(DOC, statement)
    assert exc.value.code == "INVALID_SQL"


def test_sql_timeout(monkeypatch):
    monkeypatch.setattr(documents, "SQL_TIMEOUT_SECONDS", 0.5)
    with pytest.raises(OpError) as exc:
        documents.sql(DOC, "SELECT count(*) FROM data a, data b, data c, data d")
    assert exc.value.code == "QUERY_TIMEOUT"


def test_sql_over_text_lines():
    result = documents.sql(
        LOG,
        "SELECT line_number, line FROM data WHERE line LIKE '% ERROR %' "
        "AND line_number > (SELECT line_number FROM data WHERE line LIKE '%request 40') ORDER BY line_number LIMIT 1",
    )
    assert result["rows"] == [[43, "10:00:42 ERROR request 42"]]
    assert documents.describe(LOG)["sql_table"] == "data(line_number, line)"


CONFIG = load(json.dumps({
    "environments": {
        "prod": {"services": {"svc-a": {"http": {"timeout_ms": 60000, "retries": 0}}, "svc-b": {"http": {"timeout_ms": 1000, "retries": 0}}}},
        "dev": {"services": {"svc-a": {"http": {"timeout_ms": 5000, "retries": 3}}}},
    },
}).encode(), "application/json")


def test_sql_over_an_object_of_entries_names_rows_by_key():
    result = documents.sql(CONFIG, "SELECT key FROM data WHERE http.timeout_ms >= 45000 AND http.retries = 0", path="$.environments.prod.services")
    assert result["rows"] == [["svc-a"]]
    assert result["records_path"] == "$.environments.prod.services"
    # No path and no array: the root object's entries are the rows.
    assert sorted(documents.sql(CONFIG, "SELECT key FROM data", path="$.environments")["rows"]) == [["dev"], ["prod"]]


def test_entry_name_column_avoids_a_clash_with_an_own_key_field():
    doc = load(json.dumps({"a": {"key": "own", "n": 1}}).encode(), "application/json")
    assert documents.sql(doc, "SELECT _key, key, n FROM data")["rows"] == [["a", "own", 1]]


def test_sql_on_a_scalar_path_is_a_typed_error():
    with pytest.raises(OpError) as exc:
        documents.sql(DOC, "SELECT 1", path="$.page")
    assert exc.value.code == "PATH_NO_MATCH"


# ── derive ────────────────────────────────────────────────────────────────────

def test_derive_ops_never_modify_the_document():
    before = copy.deepcopy(DOC.value)
    assert documents.derive(DOC, "jmespath", "orders[?total > `997`].id") == ["o-998", "o-999"]
    patched = documents.derive(DOC, "json_patch", [{"op": "replace", "path": "/page", "value": 2}])
    assert patched["page"] == 2
    assert documents.derive(DOC, "select", "$.orders[0:1].id") == ["o-0"]
    assert documents.derive(DOC, "sql", "SELECT id FROM data WHERE total < 2 ORDER BY id") == [{"id": "o-0"}, {"id": "o-1"}]
    assert DOC.value == before


@pytest.mark.parametrize("op, expression", [("jmespath", "orders[?"), ("json_patch", [{"op": "remove", "path": "/nope"}]), ("bogus", "x")])
def test_derive_errors_are_typed(op, expression):
    with pytest.raises(OpError):
        documents.derive(DOC, op, expression)


# ── select_json: the encoded form the /select route returns ─────────────────────

@pytest.mark.parametrize(
    "raw, content_type, path",
    [
        (b'  {"b": 1.10, "a": "\xd7\xa9\xd7\x9c\xd7\x95\xd7\x9d", "n": [1, 2]}\n', "application/json", "$"),
        (b'[{"id": 1}, {"id": 2}]', "application/json", "$[1]"),
        (b'{"id": 1}\n{"id": 2}\n', "application/x-ndjson", "$"),
        ("line one\nline two".encode(), "text/plain", "$"),
        (b'\xef\xbb\xbf{"a": 1}', "application/json", "$"),
        (b'[1, 2, 3]', "", "$"),
    ],
)
def test_select_json_is_the_selected_value(raw, content_type, path):
    document = documents.load(raw, content_type)
    encoded = documents.select_json(document, path)
    assert json.loads(encoded) == documents.select(document, path)


def test_select_json_returns_a_whole_document_byte_for_byte():
    raw = b'{"b": 1.10,  "a": "\xd7\xa9"}'
    assert documents.select_json(documents.load(raw, "application/json"), "$") == raw


def test_select_json_enforces_the_byte_limit():
    raw = json.dumps(["ש" * 100]).encode()  # 2 bytes per character
    document = documents.load(raw, "application/json")
    with pytest.raises(documents.OpError) as error:
        documents.select_json(document, "$", max_bytes=len(raw) - 1)
    assert error.value.code == "RESULT_TOO_LARGE"
    assert documents.select_json(document, "$", max_bytes=len(raw)) == raw
