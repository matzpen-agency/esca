"""
Read and derive operations over a stored payload, independent of its storage tier.

Every operation takes the payload's bytes and content type, so a pointer supports the
same operations wherever its bytes live. Every response is bounded (max_bytes,
max_rows, max_matches) and every failure is an OpError with a stable code, so callers
(agents, through the Jarvis gateway) can recover without guessing.

These functions are synchronous and CPU-bound; the broker runs them in a thread.
"""
import csv
import io
import json
import os
import re
import tempfile
import threading
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

import duckdb
import jmespath
import jsonpatch

from esca_core.ops import jsonpath
from esca_core.ops.jsonpath import JSONPathError, PathNoMatch

MAX_RESPONSE_BYTES = 256_000
DESCRIBE_SCAN_LIMIT = 100_000
DESCRIBE_FIELD_LIMIT = 50
FIND_LEAF_LIMIT = 2_000_000
SQL_TIMEOUT_SECONDS = 20
SQL_MEMORY_LIMIT = "512MB"
DERIVE_ROW_LIMIT = 1_000_000


class OpError(Exception):
    """A failed operation, with a stable code and an HTTP status."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


@dataclass(frozen=True)
class Document:
    kind: Literal["json", "csv", "text"]
    content_type: str
    raw: bytes
    value: Any = None  # json: the decoded value; csv: list of row dicts; text: the text

    @property
    def is_structured(self) -> bool:
        return self.kind in ("json", "csv")


def load(raw: bytes, content_type: str | None) -> Document:
    media_type = (content_type or "").split(";")[0].strip().lower()
    if "ndjson" in media_type or "jsonlines" in media_type:
        try:
            rows = [json.loads(line) for line in raw.decode("utf-8").splitlines() if line.strip()]
            return Document("json", media_type, raw, rows)
        except (UnicodeDecodeError, ValueError):
            raise OpError("INVALID_DOCUMENT", "The payload is not valid NDJSON.", 422)
    if "csv" in media_type:
        text = _decode(raw)
        return Document("csv", media_type, raw, list(csv.DictReader(io.StringIO(text))))
    if "json" in media_type or not media_type:
        try:
            return Document("json", media_type or "application/json", raw, json.loads(raw))
        except (UnicodeDecodeError, ValueError):
            if "json" in media_type:
                return Document("text", media_type, raw, _decode(raw))
    if media_type.startswith("text/") or any(t in media_type for t in ("xml", "javascript", "yaml", "html")) or not media_type:
        return Document("text", media_type or "text/plain", raw, _decode(raw))
    raise OpError("UNSUPPORTED_CONTENT_TYPE", f"Operations are not supported on {media_type} payloads.", 415)


def _decode(raw: bytes) -> str:
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        raise OpError("UNSUPPORTED_CONTENT_TYPE", "The payload is not UTF-8 text.", 415)


# ── select ────────────────────────────────────────────────────────────────────

def select(document: Document, path: str, max_bytes: int = MAX_RESPONSE_BYTES) -> Any:
    """The value at a JSONPath (a list of matches for wildcard/filter/slice paths)."""
    value = _selected(document, path)
    _check_size(value, max_bytes, "The selected value")
    return value


_UTF8_BOM = b"\xef\xbb\xbf"


def select_json(document: Document, path: str, max_bytes: int = MAX_RESPONSE_BYTES) -> bytes:
    """
    select(), encoded as UTF-8 JSON. The whole of a JSON document is its stored bytes:
    load() has already proven them valid JSON, so they are neither re-encoded nor copied
    into a Python structure a second time (the bytes are exactly what was saved).
    """
    whole_document = (
        path == "$" and document.kind == "json" and not _is_json_lines(document.content_type)
        and not document.raw.startswith(_UTF8_BOM) and _is_utf8(document.raw)
    )
    if whole_document:
        encoded = document.raw.strip()
    else:
        encoded = _dumps(_selected(document, path)).encode("utf-8")
    if len(encoded) > max_bytes:
        raise OpError(
            "RESULT_TOO_LARGE",
            f"The selected value is {len(encoded)} bytes, over the {max_bytes}-byte limit. Narrow the path, or page with peek.",
            413,
        )
    return encoded


def _is_json_lines(content_type: str) -> bool:
    # NDJSON loads as a list of records, but its bytes are not one JSON value.
    return "ndjson" in content_type or "jsonlines" in content_type


def _is_utf8(raw: bytes) -> bool:
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def _selected(document: Document, path: str) -> Any:
    if document.kind == "text":
        if path != "$":
            raise OpError("UNSUPPORTED_CONTENT_TYPE", "Text payloads only support the path '$'.", 415)
        return document.value
    return _select(document.value, path)


def _select(value: Any, path: str) -> Any:
    try:
        return jsonpath.select(value, path)
    except JSONPathError as exc:
        raise OpError("INVALID_PATH", str(exc), 400)
    except PathNoMatch as exc:
        raise OpError("PATH_NO_MATCH", str(exc), 422)


def _check_size(value: Any, max_bytes: int, what: str) -> None:
    size = len(_dumps(value))
    if size > max_bytes:
        raise OpError(
            "RESULT_TOO_LARGE",
            f"{what} is {size} bytes, over the {max_bytes}-byte limit. Narrow the path, or page with peek.",
            413,
        )


# ── describe ──────────────────────────────────────────────────────────────────

def main_records_path(value: Any) -> str | None:
    """The top-level array, or the largest array directly under a top-level object."""
    if isinstance(value, list):
        return "$"
    if isinstance(value, dict):
        arrays = [(key, child) for key, child in value.items() if isinstance(child, list)]
        if arrays:
            key, _ = max(arrays, key=lambda pair: len(pair[1]))
            return f"$[{json.dumps(key)}]" if not key.isidentifier() else f"$.{key}"
    return None


def describe(document: Document) -> dict[str, Any]:
    base = {"content_type": document.content_type, "size_bytes": len(document.raw)}
    if document.kind == "text":
        lines = document.value.splitlines()
        return {
            **base, "type": "text", "line_count": len(lines), "first_lines": [line[:200] for line in lines[:5]],
            "sql_table": "data(line_number, line)",
        }

    value = document.value
    records_path = main_records_path(value)
    records = _select(value, records_path) if records_path else None
    result = {**base, "type": _json_type(value), "records_path": records_path}
    if isinstance(value, dict):
        result["top_level_keys"] = list(value)[:DESCRIBE_FIELD_LIMIT]
    if records is not None:
        result["record_count"] = len(records)
        result["fields"], result["sampled"] = _field_stats(records)
    return result


def _field_stats(records: list) -> tuple[dict[str, Any], bool]:
    scanned = records[:DESCRIBE_SCAN_LIMIT]
    types: dict[str, Counter] = {}
    values: dict[str, Counter] = {}
    present: Counter = Counter()
    numbers: dict[str, list[float]] = {}
    for record in scanned:
        if not isinstance(record, dict):
            record = {"(value)": record}
        for name, value in record.items():
            if name not in types and len(types) >= DESCRIBE_FIELD_LIMIT:
                continue
            types.setdefault(name, Counter())[_json_type(value)] += 1
            present[name] += 1
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                bounds = numbers.setdefault(name, [value, value])
                bounds[0], bounds[1] = min(bounds[0], value), max(bounds[1], value)
            if isinstance(value, (str, int, float, bool)) or value is None:
                counter = values.setdefault(name, Counter())
                if len(counter) < 10_000:
                    counter[value if not isinstance(value, str) else value[:100]] += 1

    total = len(scanned)
    fields = {}
    for name, type_counts in types.items():
        null_count = type_counts.get("null", 0) + (total - present[name])
        stats: dict[str, Any] = {
            "types": dict(type_counts),
            "null_fraction": round(null_count / total, 4) if total else 0,
        }
        if name in values:
            counter = values[name]
            stats["distinct"] = len(counter) if len(counter) < 10_000 else ">=10000"
            stats["top_values"] = [[value, count] for value, count in counter.most_common(5)]
        if name in numbers:
            stats["min"], stats["max"] = numbers[name]
        fields[name] = stats
    return fields, len(records) > DESCRIBE_SCAN_LIMIT


def _json_type(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    return "array" if isinstance(value, list) else "object"


# ── peek ──────────────────────────────────────────────────────────────────────

def peek(document: Document, path: str | None = None, cursor: int = 0, limit: int = 50, max_bytes: int = 32_000) -> dict[str, Any]:
    """A page of items (array elements, object entries, CSV rows or text lines) that fits max_bytes."""
    if cursor < 0 or limit < 1:
        raise OpError("INVALID_ARGUMENT", "cursor must be >= 0 and limit >= 1.", 400)
    base = "$" if path in (None, "$") else path
    if document.kind == "text":
        if path not in (None, "$"):
            raise OpError("UNSUPPORTED_CONTENT_TYPE", "Text payloads only support the path '$'.", 415)
        items: list = document.value.splitlines()
        locations = [f"line {number}" for number in range(1, len(items) + 1)]
        entry_keys = None
    else:
        target = document.value if path in (None, "$") else _select(document.value, path)
        if isinstance(target, dict):
            items = [{key: val} for key, val in target.items()]
            locations = [_child_path(base, key) for key in target]
            entry_keys = list(target)
        elif isinstance(target, list):
            items, entry_keys = target, None
            locations = [f"{base}[{index}]" for index in range(len(target))]
        else:
            items, locations, entry_keys = [target], [base], None

    page, summarized, used = [], [], 2
    for index in range(cursor, min(cursor + limit, len(items))):
        item = items[index]
        size = len(_dumps(item)) + 1
        if used + size > max_bytes:
            if page:
                break
            # An item too large for any page is summarized, never refused: the page always
            # moves forward, and the summary says where to look inside it.
            key = entry_keys[index] if entry_keys is not None else None
            item = _summary(item[key] if key is not None else item, key, locations[index], size, max_bytes - used)
            size = len(_dumps(item)) + 1
            summarized.append(index)
        page.append(item)
        used += size
    next_cursor = cursor + len(page)
    result = {"items": page, "cursor": cursor, "next_cursor": next_cursor if next_cursor < len(items) else None, "total": len(items)}
    if summarized:
        result["summarized"] = summarized
    return result


def _child_path(base: str, key: str) -> str:
    return f"{base}.{key}" if key.isidentifier() else f"{base}[{json.dumps(key)}]"


def _summary(value: Any, entry_key: str | None, location: str, size: int, budget: int) -> Any:
    """A bounded stand-in for an item larger than a page: its shape and the path to read inside it."""
    summary: dict[str, Any] = {"path": location, "type": _json_type(value), "size_bytes": size}
    if isinstance(value, str):  # a long text line or string value: its beginning
        summary["head"] = value[: max(0, budget - 300)]
    elif isinstance(value, dict):
        summary["length"] = len(value)
        summary["keys"] = [str(key)[:100] for key in list(value)[:20]]
    elif isinstance(value, list):
        summary["length"] = len(value)
    if not isinstance(value, str) or location.startswith("$"):
        summary["hint"] = f"Too large for one page: peek or query {location}"
    def wrap(fields: dict[str, Any]) -> Any:
        return {entry_key: {"$summary": fields}} if entry_key is not None else {"$summary": fields}

    # The summary itself must fit the page: shed listed keys, then everything but the path.
    while len(_dumps(wrap(summary))) + 1 > budget and summary.get("keys"):
        summary["keys"].pop()
    if len(_dumps(wrap(summary))) + 1 > budget:
        summary = {"path": location[:max(1, budget // 2)], "size_bytes": size}
    return wrap(summary)


# ── find ──────────────────────────────────────────────────────────────────────

def find(document: Document, pattern: str, path: str | None = None, max_matches: int = 50) -> dict[str, Any]:
    """Regular-expression search (RE2: linear time, no catastrophic backtracking)."""
    if not pattern or len(pattern) > 500:
        raise OpError("INVALID_ARGUMENT", "pattern must be 1-500 characters.", 400)
    if document.kind == "text":
        if path not in (None, "$"):
            raise OpError("UNSUPPORTED_CONTENT_TYPE", "Text payloads only support the path '$'.", 415)
        rows = [(f"line {number}", line) for number, line in enumerate(document.value.splitlines(), start=1)]
    else:
        root = document.value if path in (None, "$") else _select(document.value, path)
        rows = _leaves(root, path or "$")

    con = duckdb.connect()
    try:
        con.execute("CREATE TABLE leaves(location VARCHAR, value VARCHAR)")
        if rows:
            with tempfile.TemporaryDirectory() as directory:
                source = os.path.join(directory, "leaves.ndjson")
                with open(source, "w", encoding="utf-8") as handle:
                    for location, value in rows:
                        handle.write(_dumps({"location": location, "value": value}))
                        handle.write("\n")
                con.execute(
                    "INSERT INTO leaves SELECT location, value FROM read_json(?, format='newline_delimited', "
                    "columns={'location': 'VARCHAR', 'value': 'VARCHAR'})",
                    [source],
                )
        _lock_down(con)
        try:
            total = con.execute("SELECT count(*) FROM leaves WHERE regexp_matches(value, ?)", [pattern]).fetchone()[0]
            hits = con.execute(
                "SELECT location, value FROM leaves WHERE regexp_matches(value, ?) LIMIT ?", [pattern, max_matches]
            ).fetchall()
        except duckdb.Error as exc:
            raise OpError("INVALID_ARGUMENT", f"Invalid pattern: {exc}", 400)
    finally:
        con.close()
    return {
        "matches": [{"location": location, "value": value[:300]} for location, value in hits],
        "total_matches": total,
        "truncated": total > len(hits) or len(rows) >= FIND_LEAF_LIMIT,
    }


def _leaves(value: Any, prefix: str) -> list[tuple[str, str]]:
    """(path, text) for every scalar leaf, up to FIND_LEAF_LIMIT."""
    out: list[tuple[str, str]] = []
    stack = [(prefix, value)]
    while stack and len(out) < FIND_LEAF_LIMIT:
        location, node = stack.pop()
        if isinstance(node, dict):
            stack.extend((f"{location}.{key}" if key.isidentifier() else f"{location}[{json.dumps(key)}]", child) for key, child in reversed(node.items()))
        elif isinstance(node, list):
            stack.extend((f"{location}[{index}]", child) for index, child in reversed(list(enumerate(node))))
        elif node is not None:
            out.append((location, node if isinstance(node, str) else json.dumps(node)))
    return out


# ── sql ───────────────────────────────────────────────────────────────────────

# Further documents a query may name as tables, next to `data` (joins, differences).
SQL_MAX_EXTRA_TABLES = 4
SQL_TABLE_NAME = re.compile(r"^[a-z_][a-z0-9_]{0,30}$")
Tables = dict[str, tuple["Document", str | None]]


def sql(document: Document, statement: str, path: str | None = None, max_rows: int = 200, max_bytes: int = MAX_RESPONSE_BYTES,
        tables: Tables | None = None) -> dict[str, Any]:
    """Run one read-only SELECT over the records as table `data` (and any further `tables`, by name)."""
    con, records_path = _sql_connection(document, path, tables)
    try:
        cursor = _run_select(con, statement)
        columns = [column[0] for column in cursor.description]
        fetched = cursor.fetchmany(max_rows + 1)
    finally:
        con.close()

    rows = [[_json_safe(value) for value in row] for row in fetched[:max_rows]]
    truncated = len(fetched) > max_rows
    while rows and len(_dumps({"columns": columns, "rows": rows})) > max_bytes:
        rows.pop()
        truncated = True
    return {"records_path": records_path, "columns": columns, "rows": rows, "truncated": truncated}


def _sql_rows(document: Document, statement: str, path: str | None, tables: Tables | None = None) -> list[dict[str, Any]]:
    con, _ = _sql_connection(document, path, tables)
    try:
        cursor = _run_select(con, statement)
        columns = [column[0] for column in cursor.description]
        fetched = cursor.fetchmany(DERIVE_ROW_LIMIT + 1)
    finally:
        con.close()
    if len(fetched) > DERIVE_ROW_LIMIT:
        raise OpError("RESULT_TOO_LARGE", f"The query returns more than {DERIVE_ROW_LIMIT} rows.", 413)
    return [{column: _json_safe(value) for column, value in zip(columns, row)} for row in fetched]


def check_table_names(names) -> None:
    names = list(names)
    if len(names) > SQL_MAX_EXTRA_TABLES:
        raise OpError("INVALID_ARGUMENT", f"At most {SQL_MAX_EXTRA_TABLES} further tables.", 400)
    for name in names:
        if name == "data" or not SQL_TABLE_NAME.match(name):
            raise OpError("INVALID_ARGUMENT", f"Table name {name!r}: use lowercase letters, digits and _ (not 'data').", 400)


def _sql_connection(document: Document, path: str | None, tables: Tables | None = None) -> tuple[duckdb.DuckDBPyConnection, str | None]:
    """A locked-down connection whose table `data` holds the document's records, and each
    further table (by name) the records of another document.

    Records are: CSV rows; for text, one row per line (line_number, line); for JSON, the
    array at `path` (default: the main array), or, when `path` (or the root) is an object
    rather than an array, one row per entry with the entry's name in column `key`.
    """
    tables = tables or {}
    check_table_names(tables)
    con = duckdb.connect()
    con.execute(f"SET memory_limit='{SQL_MEMORY_LIMIT}'")
    con.execute("SET threads=2")
    try:
        with tempfile.TemporaryDirectory() as directory:
            records_path = _create_table(con, directory, "data", document, path)
            for name, (other, other_path) in tables.items():
                _create_table(con, directory, name, other, other_path)
    except BaseException:
        con.close()
        raise
    _lock_down(con)
    return con, records_path


def _create_table(con: duckdb.DuckDBPyConnection, directory: str, name: str, document: Document, path: str | None) -> str | None:
    """Load one document's records into table `name` (a validated identifier); returns its records path."""
    if document.kind == "csv" and path in (None, "$"):
        source = os.path.join(directory, f"{name}.csv")
        with open(source, "wb") as handle:
            handle.write(document.raw)
        # sample_size=-1: infer column types from every row, not the first few thousand.
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_csv_auto(?, sample_size=-1)", [source])
        return None
    records_path, rows = _sql_rows_of(document, path)
    source = os.path.join(directory, f"{name}.ndjson")
    with open(source, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(_dumps(row))
            handle.write("\n")
    # sample_size=-1: a field that first appears late in the records must not be dropped.
    con.execute(f"CREATE TABLE {name} AS SELECT * FROM read_json_auto(?, format='newline_delimited', sample_size=-1)", [source])
    return records_path


def _sql_rows_of(document: Document, path: str | None) -> tuple[str | None, list[dict[str, Any]]]:
    if document.kind == "text":
        if path not in (None, "$"):
            raise OpError("UNSUPPORTED_CONTENT_TYPE", "Text payloads only support the path '$'.", 415)
        return None, [{"line_number": number, "line": line} for number, line in enumerate(document.value.splitlines(), start=1)]

    records_path = path or main_records_path(document.value) or "$"
    records = _select(document.value, records_path)
    if isinstance(records, dict):
        records = _entries(records)
    if not isinstance(records, list) or not records:
        raise OpError(
            "PATH_NO_MATCH",
            "SQL needs a non-empty array, or an object of entries, at the path (see describe's records_path).",
            422,
        )
    return records_path, [record if isinstance(record, dict) else {"value": record} for record in records]


def _entries(mapping: dict[str, Any]) -> list[dict[str, Any]]:
    """An object as rows: its name in `key` (or `_key` if the entries have their own `key`)."""
    name_column = "_key" if any(isinstance(v, dict) and "key" in v for v in mapping.values()) else "key"
    return [{name_column: key, **value} if isinstance(value, dict) else {name_column: key, "value": value} for key, value in mapping.items()]


def _lock_down(con: duckdb.DuckDBPyConnection) -> None:
    # After this the connection can read only its in-memory tables: no files, URLs or
    # extensions, and user SQL cannot change settings back.
    con.execute("SET enable_external_access=false")
    con.execute("SET lock_configuration=true")


def _run_select(con: duckdb.DuckDBPyConnection, statement: str) -> duckdb.DuckDBPyConnection:
    try:
        statements = con.extract_statements(statement)
    except duckdb.Error as exc:
        raise OpError("INVALID_SQL", f"Could not parse the query: {exc}", 400)
    if len(statements) != 1 or statements[0].type != duckdb.StatementType.SELECT:
        raise OpError("INVALID_SQL", "Exactly one read-only SELECT statement is allowed (table name: data).", 400)

    timer = threading.Timer(SQL_TIMEOUT_SECONDS, con.interrupt)
    timer.start()
    try:
        return con.execute(statement)
    except duckdb.InterruptException:
        raise OpError("QUERY_TIMEOUT", f"The query ran longer than {SQL_TIMEOUT_SECONDS}s.", 408)
    except duckdb.Error as exc:
        raise OpError("INVALID_SQL", f"The query failed: {exc}", 400)
    finally:
        timer.cancel()


def _json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    return value


# ── derive ────────────────────────────────────────────────────────────────────

DeriveOp = Literal["select", "jmespath", "json_patch", "sql"]


def derive(document: Document, op: DeriveOp, expression: Any, path: str | None = None, tables: Tables | None = None) -> Any:
    """A new JSON value computed from the document. The document itself is never modified."""
    if op == "sql":
        return _sql_rows(document, expression, path, tables)
    if tables:
        raise OpError("INVALID_ARGUMENT", "Further tables apply only to op=sql.", 400)
    if not document.is_structured:
        raise OpError("UNSUPPORTED_CONTENT_TYPE", f"{op} needs a JSON or CSV payload.", 415)
    if op == "select":
        return _select(document.value, expression)
    if op == "jmespath":
        try:
            return jmespath.search(expression, document.value)
        except jmespath.exceptions.JMESPathError as exc:
            raise OpError("INVALID_EXPRESSION", f"Invalid JMESPath expression: {exc}", 400)
    if op == "json_patch":
        try:
            return jsonpatch.apply_patch(document.value, expression, in_place=False)
        except (jsonpatch.JsonPatchException, jsonpatch.JsonPointerException, TypeError) as exc:
            raise OpError("INVALID_EXPRESSION", f"Invalid JSON Patch: {exc}", 400)
    raise OpError("INVALID_ARGUMENT", f"Unknown derive op {op!r}.", 400)


def _dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str)
