"""Load and validate one `design-model.toml` (design.md §Wire formats, §Invariants).

`schema.read` maps the TOML onto the dataclasses (keys, types, enums, names, patterns, owner
fields); this module adds the rules that span structs — references resolve, names are
unique, functional requirements are EARS, element ids never collide, ownership never loops —
and raises one `ModelError` listing every problem, so an author fixes them in one pass.
Read-only: the tool never writes the model.
"""

from __future__ import annotations

import dataclasses
import os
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


_CRITERION_ID = re.compile(r"^AC-\d+\.\d+$")  # the form punch.scenario_tags reads


def _check_requirements(m: DesignModel, problems: Problems) -> None:
    stories = {s.id for s in m.stories}
    for r in m.requirements:
        where = f"requirement '{r.id}'"
        if r.kind == "functional":
            if not _CRITERION_ID.match(r.id):
                problems.add(where, f"'{r.id}' is not AC-<n>.<m>; only that form can be a Scenario tag (AC-7.2)")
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
    anchors = set(element_ids(m))
    for d in m.decisions:
        names = {o.name for o in d.options}
        for dup in sorted({o.name for o in d.options if [x.name for x in d.options].count(o.name) > 1}):
            problems.add(f"decision '{d.id}'", f"option '{dup}' appears twice; recommended, chosen, and Choose find an option by name")
        for key, value in (("recommended", d.recommended), ("chosen", d.chosen)):
            if value is not None and value not in names:
                problems.add(f"decision '{d.id}'", f"{key} '{value}' is not one of its options")
        for a in d.affects:
            kind, sep, _ = a.partition(":")
            if not sep:
                problems.add(f"decision '{d.id}'", f"affects '{a}' is not an element id (e.g. component:{a})")
            elif kind not in ("component", "entity", "field"):
                problems.add(f"decision '{d.id}'", f"affects must name a component, entity, or field, not '{a}'")
            elif a not in anchors:
                problems.add(f"decision '{d.id}'", f"affects unknown element '{a}'")
    for r in m.requirements:
        for t in r.touches:
            if t not in anchors:
                problems.add(f"requirement '{r.id}'", f"touches unknown element '{t}'")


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


def _check_delta(m: DesignModel, own_decisions: set[str], problems: Problems) -> None:
    """A delta's links stay deterministic: touches resolve in the base; a feature's
    requirement touches and decision affects stay inside its focus set (US-6)."""
    from foundry.studio.focus import focus_set, in_focus
    base_ids = set(element_ids(m.system))
    for t in m.touches:
        if t.id.partition(":")[0] not in ("component", "entity", "field"):
            problems.add(f"touch '{t.id}'", f"touch '{t.id}' must name a component, an entity, or a field; "
                                            "an interaction or a relationship changes through its owner")
            continue
        if t.id not in base_ids:
            problems.add(f"touch '{t.id}'", f"touch '{t.id}' does not resolve in the system model")
    fs = focus_set(m)
    for r in m.requirements:
        for t in r.touches:
            if not in_focus(m, t, fs):
                problems.add(f"requirement '{r.id}'", f"touch '{t}' is outside the feature's focus set")
    for d in m.decisions:
        if d.id in own_decisions:
            for a in d.affects:
                if not in_focus(m, a, fs):
                    problems.add(f"decision '{d.id}'", f"affects '{a}' is outside the feature's focus set")


def _parse(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ModelError(f"{path}: invalid TOML: {e}") from e
    except OSError as e:
        raise ModelError(f"{path}: cannot read: {e.strerror}") from e


def load_model(path: Path | str, *, _as_base: bool = False) -> DesignModel:
    """Load one design model. With a `base`, load the system model too and return the merge
    — the base's elements plus the feature's — with the base kept as `system`."""
    path = Path(path)
    data = _parse(path)
    problems = Problems()
    model = read(DesignModel, data, "model", problems)
    model = dataclasses.replace(model, touches=tuple(  # a touch's edges belong to the component it names
        dataclasses.replace(t, interactions=tuple(dataclasses.replace(i, from_component=t.id.partition(":")[2])
                                                  for i in t.interactions)) for t in model.touches))
    own_decisions = {d.id for d in model.decisions}
    if model.base and _as_base:
        raise ModelError(f"{path}: a base model may not have its own base ('{model.base}')")
    if model.base:
        base_path = Path(os.path.normpath(path.parent / model.base))
        try:
            system = load_model(base_path, _as_base=True)
        except ModelError as e:
            raise ModelError(f"{path}:\n  model: base {base_path}: {e}") from e
        for kind, own, theirs in (("component", model.components, system.components),
                                  ("entity", model.entities, system.entities)):
            names = {x.name for x in theirs}
            for x in own:
                if x.name in names:
                    problems.add("model", f"{kind} '{x.name}' is already in the system model; touch it instead "
                                          f"([[touch]] id = \"{kind}:{x.name}\")")
        # A component touch may add outgoing interactions to the component it names.
        added: dict[str, tuple] = {}
        for t in model.touches:
            if t.interactions:
                kind, _, name = t.id.partition(":")
                if kind != "component":
                    problems.add(f"touch '{t.id}'", "only a component touch may add interactions")
                    continue
                added[name] = added.get(name, ()) + tuple(
                    dataclasses.replace(i, from_component=name) for i in t.interactions)
        base_components = tuple(dataclasses.replace(c, interactions=c.interactions + added.get(c.name, ()))
                                for c in system.components)
        model = dataclasses.replace(
            model, components=base_components + model.components, entities=system.entities + model.entities,
            decisions=system.decisions + model.decisions, system=system)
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
    if model.system is not None:
        _check_delta(model, own_decisions, problems)
    if problems.items:
        raise ModelError(f"{path}:\n  " + "\n  ".join(problems.items))
    return model
