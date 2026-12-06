"""The design model's schema, read from the dataclasses themselves (model.py `toml(...)`).

`read(cls, table, where, problems)` maps one TOML table onto a struct — keys, types,
`Literal` enums, names, patterns, nested tables, and owner fields supplied by the parent —
collecting every problem instead of stopping at the first. `json_schema()` emits the same
shape as JSON Schema for editors (`#:schema` in a TOML file). Stdlib only (foundry-v2 NF-2).
"""

from __future__ import annotations

import dataclasses
import functools
import re
import types
import typing
from pathlib import Path

from foundry.studio import model as m

SCHEMA_PATH = Path(__file__).with_name("design-model.schema.json")
_NAME = r"^\S+$"


class Problems:
    """Every violation found in one load, each as `<where>: <problem>`."""

    def __init__(self) -> None:
        self.items: list[str] = []

    def add(self, where: str, problem: str) -> None:
        self.items.append(f"{where}: {problem}")


@functools.cache
def _hints(cls) -> dict:
    """A struct's resolved field types; resolved once per struct, since every row reads them."""
    return typing.get_type_hints(cls)


def _key(f: dataclasses.Field) -> str:
    return f.metadata.get("key") or f.name


def _authored(cls) -> list[dataclasses.Field]:
    return [f for f in dataclasses.fields(cls) if not (f.metadata.get("owner") or f.metadata.get("derived"))]


def _required(f: dataclasses.Field) -> bool:
    return f.default is dataclasses.MISSING and f.default_factory is dataclasses.MISSING


def _unwrap_optional(tp):
    if typing.get_origin(tp) in (typing.Union, types.UnionType):
        args = [a for a in typing.get_args(tp) if a is not type(None)]
        if len(args) == 1:
            return args[0]
    return tp


def _item_type(tp):
    """`tuple[X, ...]` -> X, else None."""
    if typing.get_origin(tp) is tuple:
        args = typing.get_args(tp)
        if len(args) == 2 and args[1] is Ellipsis:
            return args[0]
    return None


def _table_name(cls) -> str:
    return {"DesignModel": "model"}.get(cls.__name__, cls.__name__.lower())


def _blank(tp):
    tp = _unwrap_optional(tp)
    if _item_type(tp) is not None:
        return ()
    return False if tp is bool else ""


def read(cls, table: object, where: str, problems: Problems, owner: str | None = None):
    """Build `cls` from one TOML table; problems go to `problems`, never raised."""
    hints = _hints(cls)
    if not isinstance(table, dict):
        problems.add(where, f"expected a [[{_table_name(cls)}]] table")
        table = {}
    fields = _authored(cls)
    known = {_key(f) for f in fields}
    for key in table:
        if key not in known:
            problems.add(where, f"unknown key '{key}'")
    # Name the element by its first name field once known, so errors read `entity 'User'`.
    name_field = next((f for f in fields if f.metadata.get("name")), None)
    if name_field and isinstance(table.get(_key(name_field)), str) and table[_key(name_field)]:
        where = f"{_table_name(cls)} '{table[_key(name_field)]}'"
    values: dict = {}
    for f in fields:
        key, tp = _key(f), hints[f.name]
        if key not in table:
            if _required(f):
                problems.add(where, f"missing required key '{key}'")
                values[f.name] = _blank(tp)
            continue
        values[f.name] = _value(tp, table[key], key, where, problems, f, owner_name=values.get(name_field.name) if name_field else None)
        if f.metadata.get("name"):
            _check_name(values[f.name], f"{_table_name(cls)} {f.name}", where, problems)
        pattern = f.metadata.get("pattern")
        if pattern and isinstance(values[f.name], str) and values[f.name] and not re.match(pattern, values[f.name]):
            problems.add(where, f"{f.name} must match {f.metadata.get('hint') or pattern}")
    for f in dataclasses.fields(cls):
        if f.metadata.get("owner"):
            values[f.name] = owner or ""
    return cls(**values)


def _check_name(value: object, label: str, where: str, problems: Problems) -> None:
    if not isinstance(value, str):
        return
    if not value:
        problems.add(where, f"{label} is empty")
    elif any(ch.isspace() for ch in value):
        problems.add(where, f"{label} '{value}' contains whitespace")


def _value(tp, value, key: str, where: str, problems: Problems, f, owner_name: str | None):
    tp = _unwrap_optional(tp)
    item = _item_type(tp)
    if item is not None:
        if not isinstance(value, list):
            problems.add(where, f"key '{key}' must be a list")
            return ()
        if dataclasses.is_dataclass(item):
            return tuple(read(item, v, f"{where} {key}[{i}]", problems, owner=owner_name) for i, v in enumerate(value))
        bad = [v for v in value if not isinstance(v, item)]
        if bad:
            problems.add(where, f"key '{key}' must list {item.__name__} values")
        return tuple(v for v in value if isinstance(v, item))
    if typing.get_origin(tp) is typing.Literal:
        allowed = typing.get_args(tp)
        if value not in allowed:
            problems.add(where, f"{key} '{value}' not one of {', '.join(allowed)}")
            return ""
        return value
    if not isinstance(value, tp) or (tp is not bool and isinstance(value, bool)):
        problems.add(where, f"key '{key}' must be {'bool' if tp is bool else tp.__name__}")
        return _blank(tp)
    return value


# ---- JSON Schema ------------------------------------------------------------------------

def _schema_for(tp, f=None) -> dict:
    tp = _unwrap_optional(tp)
    item = _item_type(tp)
    if item is not None:
        return {"type": "array", "items": _object(item) if dataclasses.is_dataclass(item) else _schema_for(item)}
    if typing.get_origin(tp) is typing.Literal:
        out = {"enum": list(typing.get_args(tp))}
    elif tp is bool:
        out = {"type": "boolean"}
    else:
        out = {"type": "string"}
        if f is not None and f.metadata.get("pattern"):
            out["pattern"] = f.metadata["pattern"]
        elif f is not None and f.metadata.get("name"):
            out["pattern"] = _NAME
    if f is not None and f.metadata.get("doc"):
        out["description"] = f.metadata["doc"]
    return out


def _object(cls) -> dict:
    hints = _hints(cls)
    fields = _authored(cls)
    out = {"type": "object", "additionalProperties": False,
           "properties": {_key(f): _schema_for(hints[f.name], f) for f in fields},
           "required": [_key(f) for f in fields if _required(f)]}
    if cls.__doc__:
        out = {"description": cls.__doc__.strip(), **out}
    return out


def json_schema() -> dict:
    """The JSON Schema of `design-model.toml`, from the same dataclasses `read` uses."""
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": "spec-studio design model", **_object(m.DesignModel)}
