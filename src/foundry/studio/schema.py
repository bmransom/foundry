"""The design model's schema, read from the dataclasses themselves (model.py `toml(...)`).

`read(cls, table, where, problems)` maps one TOML table onto a struct — keys, types,
`Literal` enums, names, patterns, nested tables, and owner fields supplied by the parent —
collecting every problem instead of stopping at the first. `json_schema()` emits the same
shape as JSON Schema for editors (`#:schema` in a TOML file). Stdlib only (foundry-v2 NF-2).
"""

from __future__ import annotations

import dataclasses
import functools
import inspect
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


@dataclasses.dataclass(frozen=True)
class _Slot:
    """How `read` fills one authored field, resolved once per struct."""
    name: str
    key: str
    tp: object  # the declared type
    base: object  # the type with Optional unwrapped
    item: object  # tuple[X, ...] -> X, else None
    literal: tuple | None  # a Literal's allowed values
    required: bool
    is_name: bool
    pattern: re.Pattern | None
    hint: str | None


@functools.cache
def _plan(cls) -> tuple[tuple[_Slot, ...], frozenset, _Slot | None, tuple[str, ...]]:
    """(slots, known keys, the name slot, owner fields) for one struct; every row reuses it."""
    hints = _hints(cls)
    slots = []
    for f in _authored(cls):
        tp = hints[f.name]
        base = _unwrap_optional(tp)
        pattern = f.metadata.get("pattern")
        slots.append(_Slot(f.name, _key(f), tp, base, _item_type(base),
                           typing.get_args(base) if typing.get_origin(base) is typing.Literal else None,
                           _required(f), bool(f.metadata.get("name")), re.compile(pattern) if pattern else None,
                           f.metadata.get("hint") or pattern))
    owners = tuple(f.name for f in dataclasses.fields(cls) if f.metadata.get("owner"))
    return tuple(slots), frozenset(s.key for s in slots), next((s for s in slots if s.is_name), None), owners


def read(cls, table: object, where: str, problems: Problems, owner: str | None = None):
    """Build `cls` from one TOML table; problems go to `problems`, never raised."""
    slots, known, name_slot, owners = _plan(cls)
    if not isinstance(table, dict):
        problems.add(where, f"expected a [[{_table_name(cls)}]] table")
        table = {}
    for key in table:
        if key not in known:
            problems.add(where, f"unknown key '{key}'")
    # Name the element by its first name field once known, so errors read `entity 'User'`.
    if name_slot and isinstance(table.get(name_slot.key), str) and table[name_slot.key]:
        where = f"{_table_name(cls)} '{table[name_slot.key]}'"
    values: dict = {}
    for s in slots:
        if s.key not in table:
            if s.required:
                problems.add(where, f"missing required key '{s.key}'")
                values[s.name] = _blank(s.tp)
            continue
        value = values[s.name] = _value(s, table[s.key], where, problems,
                                        owner_name=values.get(name_slot.name) if name_slot else None)
        if s.is_name:
            _check_name(value, f"{_table_name(cls)} {s.name}", where, problems)
        if s.pattern and isinstance(value, str) and value and not s.pattern.match(value):
            problems.add(where, f"{s.name} must match {s.hint}")
    for name in owners:
        values[name] = owner or ""
    return cls(**values)


def _check_name(value: object, label: str, where: str, problems: Problems) -> None:
    if not isinstance(value, str):
        return
    if not value:
        problems.add(where, f"{label} is empty")
    elif any(ch.isspace() for ch in value):
        problems.add(where, f"{label} '{value}' contains whitespace")


def _value(s: _Slot, value, where: str, problems: Problems, owner_name: str | None):
    key, tp, item = s.key, s.base, s.item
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
    if s.literal is not None:
        if value not in s.literal:
            problems.add(where, f"{key} '{value}' not one of {', '.join(s.literal)}")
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
    if cls.__doc__:  # getdoc dedents as Python 3.13+ does at compile time, so every version agrees
        out = {"description": inspect.getdoc(cls), **out}
    return out


def json_schema() -> dict:
    """The JSON Schema of `design-model.toml`, from the same dataclasses `read` uses."""
    return {"$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": "spec-studio design model", **_object(m.DesignModel)}
