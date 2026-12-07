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
    ids = [t.id for t in m.touches]
    for dup in sorted({i for i in ids if ids.count(i) > 1}):
        problems.add(f"touch '{dup}'", f"touch '{dup}' appears twice; one touch per element (AC-6.11)")
    _check_removes(m, base_ids, problems)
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


def _check_removes(m: DesignModel, base_ids: set[str], problems: Problems) -> None:
    """A remove touch names a component or an entity and carries no interactions; nothing the
    feature adds may lead to what it removes (§Folding, Removing)."""
    removed = {t.id for t in m.touches if t.change == "remove"}
    for t in m.touches:
        kind, _, ref = t.id.partition(":")
        if t.change == "remove":
            if kind not in ("component", "entity"):
                problems.add(f"touch '{t.id}'", f"touch '{t.id}' removes a {kind}; only a component or an entity "
                                                "can be removed (AC-10.10)")
            if t.interactions:
                problems.add(f"touch '{t.id}'", "a remove touch carries no interactions (AC-10.10)")
        elif kind == "field" and f"entity:{ref.split('.', 1)[0]}" in removed:
            problems.add(f"touch '{t.id}'", f"touch '{t.id}' touches a field of entity '{ref.split('.', 1)[0]}', "
                                            "which this feature removes (AC-10.12)")
    if not removed:
        return
    added = [i for c in m.components if f"component:{c.name}" not in base_ids for i in c.interactions]
    added += [i for t in m.touches if t.change != "remove" for i in t.interactions]
    for i in added:
        if f"component:{i.to_component}" in removed:
            problems.add(f"interaction '{i.from_component}->{i.to_component}'",
                         f"an edge to component '{i.to_component}', which this feature removes (AC-10.12)")
    for e in m.entities:
        if f"entity:{e.name}" not in base_ids:
            for r in e.relationships:
                if f"entity:{r.to_entity}" in removed:
                    problems.add(f"relationship '{e.name}.{r.label}'",
                                 f"an edge to entity '{r.to_entity}', which this feature removes (AC-10.12)")


def _parse(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as e:
        raise ModelError(f"{path}: invalid TOML: {e}") from e
    except OSError as e:
        raise ModelError(f"{path}: cannot read: {e.strerror}") from e


def _read(path: Path, problems: Problems) -> DesignModel:
    model = read(DesignModel, _parse(path), "model", problems)
    return dataclasses.replace(model, touches=tuple(  # a touch's edges belong to the component it names
        dataclasses.replace(t, interactions=tuple(dataclasses.replace(i, from_component=t.id.partition(":")[2])
                                                  for i in t.interactions)) for t in model.touches))


def _raise(path: Path, problems: Problems) -> None:
    if problems.items:
        raise ModelError(f"{path}:\n  " + "\n  ".join(problems.items))


def parse_model(path: Path | str) -> DesignModel:
    """A model's tables, schema-checked only: not overlaid, no cross-struct checks."""
    path, problems = Path(path), Problems()
    model = _read(path, problems)
    _raise(path, problems)
    return model


def overlay(system: DesignModel, feature: DesignModel) -> DesignModel:
    """The overlaid model: the system model with the feature's elements and its component
    touches' interactions laid over it, the system kept as `system`."""
    added: dict[str, tuple] = {}
    for t in feature.touches:
        kind, _, name = t.id.partition(":")
        if kind == "component" and t.interactions:
            added[name] = added.get(name, ()) + t.interactions
    components = tuple(dataclasses.replace(c, interactions=c.interactions + added[c.name]) if c.name in added else c
                       for c in system.components)  # untouched components stay the same objects
    return dataclasses.replace(
        feature, components=components + feature.components, entities=system.entities + feature.entities,
        decisions=system.decisions + feature.decisions, system=system)


def _check_overlay(feature: DesignModel, system: DesignModel, problems: Problems) -> None:
    for kind, own, theirs in (("component", feature.components, system.components),
                              ("entity", feature.entities, system.entities)):
        names = {x.name for x in theirs}
        for x in own:
            if x.name in names:
                problems.add("model", f"{kind} '{x.name}' is already in the system model; touch it instead "
                                      f"([[touch]] id = \"{kind}:{x.name}\")")
    for t in feature.touches:
        if t.interactions and t.id.partition(":")[0] != "component":
            problems.add(f"touch '{t.id}'", "only a component touch may add interactions")


def _system_for(path: Path, model: DesignModel, problems: Problems) -> DesignModel:
    """The system model a feature loads against: after every fold while it is in flight;
    before its own fold once folded, whose checksums it then checks (§Folding)."""
    from foundry.studio import fold as folds  # fold builds on this module
    base_path = Path(os.path.normpath(path.parent / model.base))
    try:
        log = folds.fold_log(base_path)
        own = next((f for f in log if f.feature == path.parent.name), None)
        system = folds.system_model(base_path, path.parent.parent, before=own.feature if own else None)
    except ModelError as e:
        raise ModelError(f"{path}:\n  model: base {base_path}: {e}") from e
    if own is not None:
        for message in folds.check_fold(own, model, system, base_path, first=own == log[0]):
            problems.add("model", message)
    return system


def load_model(path: Path | str, system: DesignModel | None = None) -> DesignModel:
    """Load one design model with every check. With a `base`, return the overlaid model, with
    the system model kept as `system`; `system` (internal: the fold path) supplies that system
    model and skips the feature's own-fold check."""
    path, problems = Path(path), Problems()
    model = _read(path, problems)
    own_decisions = {d.id for d in model.decisions}
    if model.base:
        if system is None:
            system = _system_for(path, model, problems)
        _check_overlay(model, system, problems)
        model = overlay(system, model)
    _check_requirements(model, problems)
    _check_references(model, problems)
    seen: set[str] = set()
    for eid in element_ids(model):
        if eid in seen:
            problems.add("model", f"element id '{eid}' collides")
        seen.add(eid)
    if model.feature != path.parent.name:
        problems.add("model", f"feature '{model.feature}' differs from its directory '{path.parent.name}'")
    _check_ownership(model, problems)
    if model.system is not None:
        _check_delta(model, own_decisions, problems)
    _raise(path, problems)
    return model
