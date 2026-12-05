"""A feature's focus (design.md §Interfaces `focus_set`, `tiers`; spec-studio US-6).

A feature model with a `base` is a delta on the system model. Its **focus set** is every
element it defines (`new`) plus every element it touches by id (`modify` / `use`). Over a
view's graph that set splits the system into tiers: the **changes** (new or modified
nodes), their **impact** (everything that depends on a change, directly or transitively —
re-check it; the walk stops at an element the feature declares it uses, since that element
is unchanged), and their **context** (what a change depends on, one step out, plus what the
feature declares it uses). Everything else is outside the feature.
"""

from __future__ import annotations

from foundry.studio.graph import to_graph
from foundry.studio.load import element_ids
from foundry.studio.model import DesignModel


def focus_set(m: DesignModel) -> dict[str, str]:
    """Element id -> `new` | `modify` | `use`; empty for a model without a base."""
    if m.system is None:
        return {}
    base = set(element_ids(m.system))
    out = {eid: "new" for eid in element_ids(m) if eid not in base}
    for t in m.touches:
        out[t.id] = t.change
    return out


def node_of(element_id: str) -> str:
    """The card an element sits on: a field on its entity, anything else on itself."""
    kind, _, ref = element_id.partition(":")
    return f"entity:{ref.split('.', 1)[0]}" if kind == "field" else element_id


def in_focus(m: DesignModel, element_id: str, fs: dict[str, str] | None = None) -> bool:
    fs = focus_set(m) if fs is None else fs
    return element_id in fs or node_of(element_id) in fs


def tiers(m: DesignModel, kind: str) -> dict[str, str]:
    """Node id -> `change` | `impact` | `context` for one view; empty without a base."""
    fs = focus_set(m)
    if not fs:
        return {}
    g = to_graph(m, kind)
    nodes = {n.id for n in g.nodes}
    changes = {node_of(e) for e, c in fs.items() if c in ("new", "modify") and node_of(e) in nodes}
    uses = {node_of(e) for e, c in fs.items() if c == "use" and node_of(e) in nodes}
    impact: set[str] = set()
    todo = list(changes)
    while todo:  # walk edges backwards: whatever depends on a change
        n = todo.pop()
        for e in g.edges:
            if e.target == n and e.source not in changes and e.source not in impact:
                impact.add(e.source)
                if e.source not in uses:  # a declared use is unchanged: its callers are not at risk
                    todo.append(e.source)
    context = {e.target for e in g.edges if e.source in changes} | uses
    out = {n: "change" for n in changes}
    out.update({n: "impact" for n in impact})
    out.update({n: "context" for n in context - changes - impact})
    return out
