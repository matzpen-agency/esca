"""
A strict JSONPath subset, evaluated over a decoded JSON document.

Supported:  $   .name   ['name']   [n] (negative ok)   [*]   [start:end]   [?(@.field <op> literal)]
with <op> one of == != < <= > >= and literal a number, 'string', "string", true, false or null.
'@.field' may be dotted ('@.customer.city'). Anything else is a JSONPathError, so a
caller never silently gets a different selection than it asked for.

select() returns the single value for a definite path (no wildcard, slice or filter),
and a list of matches otherwise.
"""
import json
import re
from dataclasses import dataclass
from typing import Any

MAX_PATH_LENGTH = 512


class JSONPathError(ValueError):
    """The path is not in the supported subset."""


class PathNoMatch(LookupError):
    """A definite path points at something that does not exist."""


@dataclass(frozen=True)
class _Step:
    kind: str  # "key" | "index" | "wildcard" | "slice" | "filter"
    key: str | None = None
    index: int | None = None
    start: int | None = None
    end: int | None = None
    field: tuple[str, ...] = ()
    op: str | None = None
    literal: Any = None


_IDENT = r"[A-Za-z_][A-Za-z0-9_\-]*"
_STEP_RE = re.compile(
    rf"""
    \.(?P<dot>{_IDENT}|\*)
  | \[\s*(?P<quoted>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")\s*\]
  | \[\s*(?P<index>-?\d+)\s*\]
  | \[\s*(?P<star>\*)\s*\]
  | \[\s*(?P<start>-?\d+)?\s*:\s*(?P<end>-?\d+)?\s*\]
  | \[\s*\?\(\s*@(?P<field>(?:\.{_IDENT})+)\s*(?P<op>==|!=|<=|>=|<|>)\s*(?P<literal>'(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*"|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null)\s*\)\s*\]
    """,
    re.VERBOSE,
)


def parse(path: str) -> list[_Step]:
    if not isinstance(path, str) or not path.startswith("$"):
        raise JSONPathError("A path must start with '$'")
    if len(path) > MAX_PATH_LENGTH:
        raise JSONPathError(f"A path must be at most {MAX_PATH_LENGTH} characters")
    steps: list[_Step] = []
    position = 1
    while position < len(path):
        match = _STEP_RE.match(path, position)
        if not match:
            raise JSONPathError(f"Unsupported path syntax at position {position}: {path[position:position + 20]!r}")
        steps.append(_step(match))
        position = match.end()
    return steps


def _step(match: re.Match) -> _Step:
    if match["dot"] is not None:
        return _Step("wildcard") if match["dot"] == "*" else _Step("key", key=match["dot"])
    if match["quoted"] is not None:
        return _Step("key", key=_unquote(match["quoted"]))
    if match["index"] is not None:
        return _Step("index", index=int(match["index"]))
    if match["star"] is not None:
        return _Step("wildcard")
    if match["op"] is not None:
        return _Step("filter", field=tuple(match["field"].split(".")[1:]), op=match["op"], literal=_literal(match["literal"]))
    return _Step(
        "slice",
        start=int(match["start"]) if match["start"] is not None else None,
        end=int(match["end"]) if match["end"] is not None else None,
    )


def _unquote(token: str) -> str:
    if token.startswith("'"):
        token = '"' + token[1:-1].replace('\\"', '"').replace('"', '\\"') + '"'
    return json.loads(token)


def _literal(token: str) -> Any:
    return _unquote(token) if token[0] in "'\"" else json.loads(token)


def is_definite(path: str) -> bool:
    return all(step.kind in ("key", "index") for step in parse(path))


def select(document: Any, path: str) -> Any:
    steps = parse(path)
    if all(step.kind in ("key", "index") for step in steps):
        return _definite(document, steps, path)
    matches = [document]
    for step in steps:
        matches = [child for node in matches for child in _children(node, step)]
    return matches


def _definite(document: Any, steps: list[_Step], path: str) -> Any:
    node = document
    for step in steps:
        try:
            if step.kind == "key":
                if not isinstance(node, dict):
                    raise KeyError(step.key)
                node = node[step.key]
            else:
                if not isinstance(node, list):
                    raise IndexError(step.index)
                node = node[step.index]
        except (KeyError, IndexError) as exc:
            raise PathNoMatch(f"{path} does not match anything in the document") from exc
    return node


def _children(node: Any, step: _Step) -> list[Any]:
    if step.kind == "key":
        return [node[step.key]] if isinstance(node, dict) and step.key in node else []
    if step.kind == "index":
        if isinstance(node, list) and -len(node) <= step.index < len(node):
            return [node[step.index]]
        return []
    if step.kind == "wildcard":
        if isinstance(node, list):
            return list(node)
        return list(node.values()) if isinstance(node, dict) else []
    if step.kind == "slice":
        return node[step.start:step.end] if isinstance(node, list) else []
    # filter: applies to the elements of an array
    if not isinstance(node, list):
        return []
    return [item for item in node if _matches(item, step)]


def _matches(item: Any, step: _Step) -> bool:
    value = item
    for name in step.field:
        if not isinstance(value, dict) or name not in value:
            return False
        value = value[name]
    try:
        if step.op == "==":
            return value == step.literal
        if step.op == "!=":
            return value != step.literal
        if value is None or step.literal is None or isinstance(value, bool) != isinstance(step.literal, bool):
            return False
        if step.op == "<":
            return value < step.literal
        if step.op == "<=":
            return value <= step.literal
        if step.op == ">":
            return value > step.literal
        return value >= step.literal
    except TypeError:  # e.g. comparing a string with a number: not a match
        return False
