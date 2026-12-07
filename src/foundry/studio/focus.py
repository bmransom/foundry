"""A feature's focus (design.md Public surface: `focus_set`, `focus_tiers`; spec-studio US-6).

A feature model with a `base` is a delta on the system model. Its **focus set** is every
element it defines (`new`) plus every element it touches by id (`modify` / `use` /
`remove`). Over a view's graph that set splits the system into tiers: the **changes** (new,
modified, or removed nodes), their **impact** (everything that depends on a change, directly or transitively —
re-check it; the walk stops at an element the feature declares it uses, since that element
is unchanged), and their **context** (what a change depends on, one step out, plus what the
feature declares it uses). Everything else is outside the feature.
"""

from __future__ import annotations

from collections import deque

from foundry.studio.graph import to_graph
from foundry.studio.load import element_ids
from foundry.studio.model import DesignModel


def focus_set(m: DesignModel) -> dict[str, str]:
    """Element id -> `new` | `modify` | `use` | `remove`; empty for a model without a base."""
    if m.system is None:
        return {}
    base = set(element_ids(m.system))
    out = {eid: "new" for eid in element_ids(m) if eid not in base}
    for t in m.touches:
        out[t.id] = t.change
    return out


def node_of(element_id: str) -> str:
    """The design card an element sits on: a field on its entity, anything else on itself."""
    kind, _, ref = element_id.partition(":")
    return f"entity:{ref.split('.', 1)[0]}" if kind == "field" else element_id


def in_focus(m: DesignModel, element_id: str, fs: dict[str, str] | None = None) -> bool:
    fs = focus_set(m) if fs is None else fs
    return element_id in fs or node_of(element_id) in fs


def _walk(m: DesignModel, kind: str):
    """(changes, uses, parent, graph): `parent[x]` is the element x depends on, one step
    nearer a change. Breadth-first, so each path is a shortest one; the walk stops at a
    declared use (unchanged, so its callers are not at risk)."""
    fs = focus_set(m)
    g = to_graph(m, kind)
    nodes = {n.id for n in g.nodes}
    changes = {node_of(e) for e, c in fs.items() if c in ("new", "modify", "remove") and node_of(e) in nodes}
    uses = {node_of(e) for e, c in fs.items() if c == "use" and node_of(e) in nodes}
    parent: dict[str, str] = {}
    queue = deque(sorted(changes))
    while queue:  # walk edges backwards: whatever depends on a change
        n = queue.popleft()
        for e in g.edges:
            if e.target == n and e.source not in changes and e.source not in parent:
                parent[e.source] = n
                if e.source not in uses:
                    queue.append(e.source)
    return changes, uses, parent, g


def impact_paths(m: DesignModel, kind: str) -> dict[str, list[str]]:
    """Impacted node -> its dependency path to the change that impacts it (US-8: impact
    with its reason). Empty without a base."""
    if not focus_set(m):
        return {}
    changes, _, parent, _ = _walk(m, kind)
    out = {}
    for x in parent:
        path = [x]
        while path[-1] not in changes:
            path.append(parent[path[-1]])
        out[x] = path
    return out


def focus_tiers(m: DesignModel, kind: str) -> dict[str, str]:
    """Node id -> `change` | `impact` | `context` for one view; empty without a base."""
    if not focus_set(m):
        return {}
    changes, uses, parent, g = _walk(m, kind)
    impact = set(parent)
    context = {e.target for e in g.edges if e.source in changes} | uses
    out = {n: "change" for n in changes}
    out.update({n: "impact" for n in impact})
    out.update({n: "context" for n in context - changes - impact})
    return out
