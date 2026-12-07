"""The side bar's trees and the change decorations (design.md §Interfaces `explorer_tree`):
derived from the model on every read, so the Explorer, the Changes view, the canvas, and the
Inspector agree. Shaped after VS Code's TreeView API (`TreeItem`); the decorations are the
source-control letters A / M / U / D / I."""

from __future__ import annotations

from dataclasses import dataclass

from foundry.studio.focus import focus_set, impact_paths, focus_tiers
from foundry.studio.load import element_ids
from foundry.studio.model import DesignModel


@dataclass(frozen=True)
class TreeItem:
    id: str  # an element id, or group:<path> for a folder
    label: str
    kind: str  # story | requirement | component | entity | field | decision | group | context (a bounded-context folder)
    description: str | None = None  # secondary text
    decoration: str | None = None  # A | M | U | D | I, feature models only
    checked: bool | None = None  # requirements: whether a Scenario checks it
    children: tuple[TreeItem, ...] = ()


def _kind(element_id: str) -> str:
    return element_id.split(":", 1)[0]


def _ref(element_id: str) -> str:
    return element_id.split(":", 1)[1]


def _all_tiers(m: DesignModel) -> dict[str, str]:
    return {**focus_tiers(m, "architecture"), **focus_tiers(m, "data-model")}


def decorations(m: DesignModel) -> dict[str, str]:
    """Element id -> A (added) | M (modified) | U (used) | D (removed) | I (impact); empty
    without a base. A removed element's fields and every edge to or from it are D too."""
    if m.system is None:
        return {}
    fs, tier, base = focus_set(m), _all_tiers(m), set(element_ids(m.system))
    out: dict[str, str] = {}
    ids = element_ids(m)
    for eid in ids:
        if _kind(eid) in ("component", "entity"):
            t, change = tier.get(eid), fs.get(eid)
            letter = ({"new": "A", "remove": "D"}.get(change, "M") if t == "change" else "I" if t == "impact"
                      else "U" if change == "use" else None)
            if letter:
                out[eid] = letter
    for eid in ids:
        kind = _kind(eid)
        if kind in ("field", "relationship"):
            if out.get("entity:" + _ref(eid).split(".", 1)[0]) == "A":
                out[eid] = "A"
        elif kind not in ("component", "entity") and eid not in base:
            out[eid] = "A"
    gone = {eid for eid, c in fs.items() if c == "remove"}
    if gone:
        for c in m.components:
            for i in c.interactions:
                if {f"component:{c.name}", f"component:{i.to_component}"} & gone:
                    out[f"interaction:{c.name}->{i.to_component}"] = "D"
        for e in m.entities:
            if f"entity:{e.name}" in gone:
                out.update({f"field:{e.name}.{f.name}": "D" for f in e.fields})
            for r in e.relationships:
                if {f"entity:{e.name}", f"entity:{r.to_entity}"} & gone:
                    out[f"relationship:{e.name}.{r.label}"] = "D"
    return out


def _by_context(prefix: str, elements: list, context_of, make) -> tuple[TreeItem, ...]:
    """Context folders first (in first-appearance order), then the elements with none."""
    folders: dict[str, list[TreeItem]] = {}
    loose: list[TreeItem] = []
    for e in elements:
        ctx = context_of(e)
        (folders.setdefault(ctx, []) if ctx else loose).append(make(e))
    return tuple(TreeItem(f"{prefix}/{ctx}", ctx, "context", children=tuple(items)) for ctx, items in folders.items()) + tuple(loose)


def explorer_tree(m: DesignModel, scope: str = "system", evidence: dict[str, str] | None = None) -> list[TreeItem]:
    """The Explorer: Requirements, Architecture, Data model, Decisions. `scope="focus"` keeps the
    focus-tier components and entities and the feature's own decisions."""
    evidence = evidence or {}
    deco = decorations(m)
    focus = scope == "focus" and m.system is not None
    keep = _all_tiers(m) if focus else None
    base_decisions = {d.id for d in m.system.decisions} if m.system is not None else set()

    def item(eid: str, label: str, description: str | None = None, children=(), checked: bool | None = None) -> TreeItem:
        return TreeItem(eid, label, _kind(eid), description, deco.get(eid), checked, tuple(children))

    stories = [item(f"story:{s.id}", s.id, s.title, [
        item(f"requirement:{r.id}", r.id, r.statement, checked=r.id in evidence)
        for r in m.requirements if r.kind == "functional" and r.story == s.id]) for s in m.stories]
    nfrs = [item(f"requirement:{r.id}", r.id, r.category) for r in m.requirements if r.kind == "non-functional"]
    if nfrs:
        stories.append(TreeItem("group:requirements/non-functional", "Non-functional", "group", children=tuple(nfrs)))
    components = [c for c in m.components if keep is None or f"component:{c.name}" in keep]
    entities = [e for e in m.entities if keep is None or f"entity:{e.name}" in keep]
    architecture = _by_context("group:architecture", components, lambda c: c.context,
                               lambda c: item(f"component:{c.name}", c.name, c.kind))
    data_model = _by_context("group:data-model", entities, lambda e: e.context, lambda e: item(
        f"entity:{e.name}", e.name, None,
        [item(f"field:{e.name}.{f.name}", f.name + ("?" if f.optional else ""), f.type) for f in e.fields]))
    decisions = [item(f"decision:{d.id}", d.id, d.status) for d in m.decisions if not (focus and d.id in base_decisions)]
    return [
        TreeItem("group:requirements", "Requirements", "group", children=tuple(stories)),
        TreeItem("group:architecture", "Architecture", "group", children=architecture),
        TreeItem("group:data-model", "Data model", "group", children=data_model),
        TreeItem("group:decisions", "Decisions", "group", children=tuple(decisions)),
    ]


def changes_tree(m: DesignModel) -> list[TreeItem]:
    """The Changes view: Added, Modified, Removed, Uses, Impact (with each dependency path);
    empty without a base. A used element that a change impacts shows under both Uses and Impact."""
    if m.system is None:
        return []
    deco, fs = decorations(m), focus_set(m)
    touch = {t.id: t for t in m.touches}
    paths = {**impact_paths(m, "architecture"), **impact_paths(m, "data-model")}
    nodes = [(f"component:{c.name}", c.name, c.context or c.kind) for c in m.components]
    nodes += [(f"entity:{e.name}", e.name, e.context or "entity") for e in m.entities]
    note = lambda eid: touch[eid].note if eid in touch else None
    via = lambda eid: "via " + " → ".join(_ref(p) for p in paths[eid][1:]) if eid in paths else None
    groups = (
        ("added", "Added", lambda eid: deco.get(eid) == "A", lambda eid, ctx: ctx),
        ("modified", "Modified", lambda eid: deco.get(eid) == "M", lambda eid, ctx: note(eid)),
        ("removed", "Removed", lambda eid: deco.get(eid) == "D", lambda eid, ctx: note(eid)),
        ("uses", "Uses", lambda eid: fs.get(eid) == "use", lambda eid, ctx: note(eid)),
        ("impact", "Impact", lambda eid: deco.get(eid) == "I", lambda eid, ctx: via(eid)),
    )
    out = []
    for key, label, member, describe in groups:
        rows = tuple(TreeItem(eid, name, _kind(eid), describe(eid, ctx), deco.get(eid)) for eid, name, ctx in nodes if member(eid))
        if rows:
            out.append(TreeItem(f"group:changes/{key}", f"{label} ({len(rows)})", "group", children=rows))
    return out
