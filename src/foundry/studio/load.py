"""Load and validate one `design-model.toml` (design.md §Wire formats, §Invariants).

`load_model` maps each TOML table to its struct (an `Interaction` / `Relationship` takes its
owner from the parent table), then checks every rule — keys, types, names, enums, references,
EARS, element-id uniqueness — and raises one `ModelError` listing every problem, so an author
fixes them in one pass. Read-only: the tool never writes the model.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from foundry.studio.model import (
    Component, Decision, DesignModel, Entity, Field, Interaction, ModelError, Relationship,
    Requirement, Story,
)

REQUIREMENT_KINDS = ("functional", "non-functional")
NFR_CATEGORIES = ("performance", "security", "reliability", "operability", "maintainability", "cost", "usability")
COMPONENT_KINDS = ("service", "module", "store", "external")
RELATIONSHIP_KINDS = ("has-one", "has-many", "references")
DECISION_STATUSES = ("open", "accepted", "superseded")

_EARS_OPENERS = ("WHEN ", "WHILE ", "IF ", "WHERE ", "THE ")
_SHALL = re.compile(r"\bSHALL\b")
_ABLE_TO = re.compile(r"\bSHALL\s+be\s+able\s+to\b", re.IGNORECASE)
_STORY_ID = re.compile(r"^US-\d+$")

# table -> (required keys with types, optional keys with types)
_SCHEMA: dict[str, tuple[dict[str, type], dict[str, type]]] = {
    "model": ({"feature": str, "title": str, "summary": str},
              {"story": list, "requirement": list, "component": list, "entity": list, "decision": list}),
    "story": ({"id": str, "title": str}, {}),
    "requirement": ({"id": str, "kind": str, "statement": str}, {"story": str, "category": str}),
    "component": ({"name": str, "kind": str, "summary": str}, {"interaction": list, "context": str}),
    "interaction": ({"to": str, "label": str}, {}),
    "entity": ({"name": str, "summary": str}, {"fields": list, "relationship": list, "context": str}),
    "field": ({"name": str, "type": str}, {"optional": bool}),
    "relationship": ({"to": str, "kind": str, "label": str}, {}),
    "decision": ({"id": str, "title": str, "status": str}, {"affects": list, "adr_ref": str}),
}


class _Problems:
    def __init__(self) -> None:
        self.items: list[str] = []

    def add(self, where: str, problem: str) -> None:
        self.items.append(f"{where}: {problem}")


def _check_keys(table: str, where: str, data: object, problems: _Problems) -> dict:
    """Shape-check one table; return it (or {} when it is not a table)."""
    if not isinstance(data, dict):
        problems.add(where, f"expected a [[{table}]] table")
        return {}
    required, optional = _SCHEMA[table]
    for key in data:
        if key not in required and key not in optional:
            problems.add(where, f"unknown key '{key}'")
    for key, typ in required.items():
        if key not in data:
            problems.add(where, f"missing required key '{key}'")
        elif not isinstance(data[key], typ):
            problems.add(where, f"key '{key}' must be {typ.__name__}")
    for key, typ in optional.items():
        if key in data and not isinstance(data[key], typ):
            problems.add(where, f"key '{key}' must be {typ.__name__}")
    return data


def _name(where: str, label: str, value: object, problems: _Problems) -> str:
    """A name is a non-empty string with no whitespace."""
    if not isinstance(value, str):
        return ""
    if not value:
        problems.add(where, f"{label} is empty")
    elif any(ch.isspace() for ch in value):
        problems.add(where, f"{label} '{value}' contains whitespace")
    return value


def _enum(where: str, label: str, value: object, allowed: tuple[str, ...], problems: _Problems) -> str:
    if isinstance(value, str) and value not in allowed:
        problems.add(where, f"{label} '{value}' not one of {', '.join(allowed)}")
    return value if isinstance(value, str) else ""


def _unique(kind: str, names: list[str], problems: _Problems, scope: str = "model") -> None:
    seen: set[str] = set()
    for n in names:
        if n and n in seen:
            problems.add(scope, f"duplicate {kind} '{n}'")
        seen.add(n)


def _tables(data: dict, key: str) -> list:
    value = data.get(key, [])
    return value if isinstance(value, list) else []


def _is_ears(statement: str) -> bool:
    return statement.lstrip().startswith(_EARS_OPENERS) and bool(_SHALL.search(statement))


def _parse(data: dict, problems: _Problems) -> DesignModel:
    _check_keys("model", "model", data, problems)

    stories = []
    for i, raw in enumerate(_tables(data, "story")):
        t = _check_keys("story", f"story[{i}]", raw, problems)
        sid = _name(f"story[{i}]", "story id", t.get("id"), problems)
        if sid and not _STORY_ID.match(sid):
            problems.add(f"story '{sid}'", "id must match US-<n>")
        stories.append(Story(sid, t.get("title", "")))

    requirements = []
    for i, raw in enumerate(_tables(data, "requirement")):
        t = _check_keys("requirement", f"requirement[{i}]", raw, problems)
        rid = _name(f"requirement[{i}]", "requirement id", t.get("id"), problems)
        where = f"requirement '{rid}'"
        kind = _enum(where, "kind", t.get("kind"), REQUIREMENT_KINDS, problems)
        statement = t.get("statement", "") if isinstance(t.get("statement"), str) else ""
        if kind == "functional":
            if "category" in t:
                problems.add(where, "a functional requirement takes no category")
            if "story" not in t:
                problems.add(where, "a functional requirement needs a story")
            if not _is_ears(statement):
                problems.add(where, "a functional statement must be EARS (WHEN/WHILE/IF/WHERE/THE … SHALL …)")
            elif _ABLE_TO.search(statement):
                problems.add(where, "'SHALL be able to' states a user capability; state the system response")
        elif kind == "non-functional":
            if "story" in t:
                problems.add(where, "a non-functional requirement takes no story")
            if "category" not in t:
                problems.add(where, "a non-functional requirement needs a category")
            else:
                _enum(where, "category", t["category"], NFR_CATEGORIES, problems)
        requirements.append(Requirement(rid, kind, statement, t.get("story"), t.get("category")))

    components = []
    for i, raw in enumerate(_tables(data, "component")):
        t = _check_keys("component", f"component[{i}]", raw, problems)
        name = _name(f"component[{i}]", "component name", t.get("name"), problems)
        where = f"component '{name}'"
        kind = _enum(where, "kind", t.get("kind"), COMPONENT_KINDS, problems)
        interactions = []
        for j, iraw in enumerate(_tables(t, "interaction")):
            it = _check_keys("interaction", f"{where} interaction[{j}]", iraw, problems)
            interactions.append(Interaction(name, it.get("to", ""), it.get("label", "")))
        components.append(Component(name, kind, t.get("summary", ""), tuple(interactions), t.get("context")))

    entities = []
    for i, raw in enumerate(_tables(data, "entity")):
        t = _check_keys("entity", f"entity[{i}]", raw, problems)
        name = _name(f"entity[{i}]", "entity name", t.get("name"), problems)
        where = f"entity '{name}'"
        fields = []
        for j, fraw in enumerate(_tables(t, "fields")):
            ft = _check_keys("field", f"{where} field[{j}]", fraw, problems)
            fname = _name(f"{where} field[{j}]", "field name", ft.get("name"), problems)
            optional = ft.get("optional", False)
            fields.append(Field(fname, ft.get("type", ""), optional if isinstance(optional, bool) else False))
        _unique("field", [f.name for f in fields], problems, where)
        rels = []
        for j, rraw in enumerate(_tables(t, "relationship")):
            rt = _check_keys("relationship", f"{where} relationship[{j}]", rraw, problems)
            label = _name(f"{where} relationship[{j}]", "relationship label", rt.get("label"), problems)
            kind = _enum(f"{where} relationship '{label}'", "kind", rt.get("kind"), RELATIONSHIP_KINDS, problems)
            rels.append(Relationship(name, rt.get("to", ""), kind, label))
        _unique("relationship label", [r.label for r in rels], problems, where)
        entities.append(Entity(name, t.get("summary", ""), tuple(fields), tuple(rels), t.get("context")))

    decisions = []
    for i, raw in enumerate(_tables(data, "decision")):
        t = _check_keys("decision", f"decision[{i}]", raw, problems)
        did = _name(f"decision[{i}]", "decision id", t.get("id"), problems)
        status = _enum(f"decision '{did}'", "status", t.get("status"), DECISION_STATUSES, problems)
        affects = tuple(a for a in _tables(t, "affects") if isinstance(a, str))
        decisions.append(Decision(did, t.get("title", ""), status, affects, t.get("adr_ref")))

    return DesignModel(
        feature=data.get("feature", "") if isinstance(data.get("feature"), str) else "",
        title=data.get("title", "") if isinstance(data.get("title"), str) else "",
        summary=data.get("summary", "") if isinstance(data.get("summary"), str) else "",
        stories=tuple(stories), requirements=tuple(requirements), components=tuple(components),
        entities=tuple(entities), decisions=tuple(decisions),
    )


def _check_references(m: DesignModel, problems: _Problems) -> None:
    _unique("story", [s.id for s in m.stories], problems)
    _unique("requirement", [r.id for r in m.requirements], problems)
    _unique("component", [c.name for c in m.components], problems)
    _unique("entity", [e.name for e in m.entities], problems)
    _unique("decision", [d.id for d in m.decisions], problems)
    stories = {s.id for s in m.stories}
    components = {c.name for c in m.components}
    entities = {e.name for e in m.entities}
    for r in m.requirements:
        if r.story is not None and r.story not in stories:
            problems.add(f"requirement '{r.id}'", f"unknown story '{r.story}'")
    for c in m.components:
        _unique("interaction", [f"{i.from_component}->{i.to_component}" for i in c.interactions],
                problems, f"component '{c.name}'")
        for i in c.interactions:
            if i.to_component not in components:
                problems.add(f"component '{c.name}'", f"interaction to unknown component '{i.to_component}'")
    for e in m.entities:
        for r in e.relationships:
            if r.to_entity not in entities:
                problems.add(f"entity '{e.name}'", f"relationship '{r.label}' to unknown entity '{r.to_entity}'")
    for d in m.decisions:
        for a in d.affects:
            if a not in components:
                problems.add(f"decision '{d.id}'", f"affects unknown component '{a}'")


def element_ids(m: DesignModel) -> list[str]:
    """Every element id in model order (duplicates kept, so collisions stay visible)."""
    ids = [f"story:{s.id}" for s in m.stories]
    ids += [f"requirement:{r.id}" for r in m.requirements]
    for c in m.components:
        ids.append(f"component:{c.name}")
        ids += [f"interaction:{i.from_component}->{i.to_component}" for i in c.interactions]
    ids += [f"decision:{d.id}" for d in m.decisions]
    for e in m.entities:
        ids.append(f"entity:{e.name}")
        ids += [f"field:{e.name}.{f.name}" for f in e.fields]
        ids += [f"relationship:{e.name}.{r.label}" for r in e.relationships]
    return ids


def anchor_ids(m: DesignModel) -> set[str]:
    """Every element id — the universe a comment may anchor to."""
    return set(element_ids(m))


def load_model(path: Path | str) -> DesignModel:
    path = Path(path)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ModelError(f"{path}: invalid TOML: {e}") from e
    except OSError as e:
        raise ModelError(f"{path}: cannot read: {e.strerror}") from e
    problems = _Problems()
    model = _parse(data, problems)
    _check_references(model, problems)
    seen: set[str] = set()
    for eid in element_ids(model):
        if eid in seen:
            problems.add("model", f"element id '{eid}' collides")
        seen.add(eid)
    if model.feature and model.feature != path.parent.name:
        problems.add("model", f"feature '{model.feature}' differs from its directory '{path.parent.name}'")
    if problems.items:
        raise ModelError(f"{path}:\n  " + "\n  ".join(problems.items))
    return model
