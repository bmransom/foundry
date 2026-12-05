"""Load and validate one `design-model.toml` (design.md §Wire formats, §Invariants).

`schema.read` maps the TOML onto the dataclasses (keys, types, enums, names, patterns, owner
fields); this module adds the rules that span structs — references resolve, names are
unique, functional requirements are EARS, element ids never collide, ownership never loops —
and raises one `ModelError` listing every problem, so an author fixes them in one pass.
Read-only: the tool never writes the model.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

from foundry.studio.model import DesignModel, ModelError
from foundry.studio.schema import Problems, read

_EARS_OPENERS = ("WHEN ", "WHILE ", "IF ", "WHERE ", "THE ")
_SHALL = re.compile(r"\bSHALL\b")
_ABLE_TO = re.compile(r"\bSHALL\s+be\s+able\s+to\b", re.IGNORECASE)


def _unique(kind: str, names: list[str], problems: Problems, scope: str = "model") -> None:
    seen: set[str] = set()
    for n in names:
        if n and n in seen:
            problems.add(scope, f"duplicate {kind} '{n}'")
        seen.add(n)


def _check_requirements(m: DesignModel, problems: Problems) -> None:
    stories = {s.id for s in m.stories}
    for r in m.requirements:
        where = f"requirement '{r.id}'"
        if r.kind == "functional":
            if r.category is not None:
                problems.add(where, "a functional requirement takes no category")
            if r.story is None:
                problems.add(where, "a functional requirement needs a story")
            elif r.story not in stories:
                problems.add(where, f"unknown story '{r.story}'")
            if not (r.statement.lstrip().startswith(_EARS_OPENERS) and _SHALL.search(r.statement)):
                problems.add(where, "a functional statement must be EARS (WHEN/WHILE/IF/WHERE/THE … SHALL …)")
            elif _ABLE_TO.search(r.statement):
                problems.add(where, "'SHALL be able to' states a user capability; state the system response")
        elif r.kind == "non-functional":
            if r.story is not None:
                problems.add(where, "a non-functional requirement takes no story")
            if r.category is None:
                problems.add(where, "a non-functional requirement needs a category")


def _check_references(m: DesignModel, problems: Problems) -> None:
    _unique("story", [s.id for s in m.stories], problems)
    _unique("requirement", [r.id for r in m.requirements], problems)
    _unique("component", [c.name for c in m.components], problems)
    _unique("entity", [e.name for e in m.entities], problems)
    _unique("decision", [d.id for d in m.decisions], problems)
    components = {c.name for c in m.components}
    entities = {e.name for e in m.entities}
    for c in m.components:
        _unique("interaction", [f"{i.from_component}->{i.to_component}" for i in c.interactions],
                problems, f"component '{c.name}'")
        for i in c.interactions:
            if i.to_component not in components:
                problems.add(f"component '{c.name}'", f"interaction to unknown component '{i.to_component}'")
    for e in m.entities:
        _unique("field", [f.name for f in e.fields], problems, f"entity '{e.name}'")
        _unique("relationship label", [r.label for r in e.relationships], problems, f"entity '{e.name}'")
        for r in e.relationships:
            if r.to_entity not in entities:
                problems.add(f"entity '{e.name}'", f"relationship '{r.label}' to unknown entity '{r.to_entity}'")
    for d in m.decisions:
        for a in d.affects:
            if a not in components:
                problems.add(f"decision '{d.id}'", f"affects unknown component '{a}'")


def _check_ownership(m: DesignModel, problems: Problems) -> None:
    """Ownership (has-one / has-many) may not loop, except a type that contains itself."""
    from foundry.studio.graph import OWNERSHIP, strongly_connected, to_graph
    entities = {e.name for e in m.entities}
    if any(r.to_entity not in entities for e in m.entities for r in e.relationships):
        return  # dangling references are already reported; the graph would be partial
    for group in strongly_connected(to_graph(m, "data-model", kinds=OWNERSHIP)):
        if len(group) > 1:
            problems.add("model", "ownership cycle: " + " -> ".join(group + [group[0]]))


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
    problems = Problems()
    model = read(DesignModel, data, "model", problems)
    _check_requirements(model, problems)
    _check_references(model, problems)
    seen: set[str] = set()
    for eid in element_ids(model):
        if eid in seen:
            problems.add("model", f"element id '{eid}' collides")
        seen.add(eid)
    if model.feature and model.feature != path.parent.name:
        problems.add("model", f"feature '{model.feature}' differs from its directory '{path.parent.name}'")
    _check_ownership(model, problems)
    if problems.items:
        raise ModelError(f"{path}:\n  " + "\n  ".join(problems.items))
    return model
