"""Each view as a directed graph (design.md §Public surface `Graph`).

The one topology the layout, the anchor checks, the cycle rules, and spec generation read.
Acyclicity is a property to check, not a type: `strongly_connected` finds every cycle, and
`build_order` collapses each into one step, so any graph yields waves (things that can land
together) — for an acyclic architecture, the build order. Stdlib only (`graphlib`).
"""

from __future__ import annotations

from dataclasses import dataclass
from graphlib import TopologicalSorter

from foundry.studio.model import DesignModel

OWNERSHIP = ("has-one", "has-many")


@dataclass(frozen=True)
class Node:
    id: str  # the element id: component:<name> | entity:<name>
    label: str
    kind: str  # a component kind, or "entity"
    context: str | None = None


@dataclass(frozen=True)
class Edge:
    id: str  # the element id: interaction:<a>-><b> | relationship:<entity>.<label>
    source: str  # node id; the source depends on the target
    target: str
    label: str
    kind: str  # interaction | has-one | has-many | references | depends-on
    source_row: str | None = None  # the field the edge leaves from, if it names one


@dataclass(frozen=True)
class Graph:
    kind: str  # architecture | data-model
    nodes: tuple[Node, ...]
    edges: tuple[Edge, ...]

    def successors(self, node_id: str) -> tuple[str, ...]:
        return tuple(e.target for e in self.edges if e.source == node_id)


def to_graph(m: DesignModel, kind: str, kinds: tuple[str, ...] | None = None) -> Graph:
    """The view's graph; `kinds` keeps only edges of those kinds."""
    if kind == "architecture":
        nodes = tuple(Node(f"component:{c.name}", c.name, c.kind, c.context) for c in m.components)
        edges = tuple(Edge(f"interaction:{i.from_component}->{i.to_component}", f"component:{i.from_component}",
                           f"component:{i.to_component}", i.label, "interaction")
                      for c in m.components for i in c.interactions)
    elif kind == "data-model":
        nodes = tuple(Node(f"entity:{e.name}", e.name, "entity", e.context) for e in m.entities)
        edges = tuple(Edge(f"relationship:{e.name}.{r.label}", f"entity:{e.name}", f"entity:{r.to_entity}", r.label,
                           r.kind, f"field:{e.name}.{r.label}" if r.label in {f.name for f in e.fields} else None)
                      for e in m.entities for r in e.relationships)
    else:
        raise ValueError(f"unknown view kind '{kind}' (architecture | data-model)")
    if kinds is not None:
        edges = tuple(e for e in edges if e.kind in kinds)
    return Graph(kind, nodes, edges)


def strongly_connected(g: Graph) -> list[list[str]]:
    """Tarjan's strongly connected components, in node order within each group. A group of
    more than one node is a cycle; a self-loop stays a group of one."""
    index: dict[str, int] = {}
    low: dict[str, int] = {}
    stack: list[str] = []
    on_stack: set[str] = set()
    out: list[list[str]] = []
    order = {n.id: i for i, n in enumerate(g.nodes)}
    succ = {n.id: [t for t in g.successors(n.id) if t != n.id] for n in g.nodes}
    for root in order:
        if root in index:
            continue
        work = [(root, iter(succ[root]))]
        index[root] = low[root] = len(index)
        stack.append(root); on_stack.add(root)
        while work:
            node, it = work[-1]
            nxt = next(it, None)
            if nxt is not None:
                if nxt not in index:
                    index[nxt] = low[nxt] = len(index)
                    stack.append(nxt); on_stack.add(nxt)
                    work.append((nxt, iter(succ[nxt])))
                elif nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
                continue
            work.pop()
            if work:
                low[work[-1][0]] = min(low[work[-1][0]], low[node])
            if low[node] == index[node]:
                group = []
                while True:
                    top = stack.pop(); on_stack.discard(top); group.append(top)
                    if top == node:
                        break
                out.append(sorted(group, key=order.get))
    return out


def build_order(g: Graph) -> list[list[str]]:
    """Waves of node ids: each wave depends only on earlier ones (a target before its
    source); a cycle lands whole in one wave."""
    groups = strongly_connected(g)
    group_of = {n: i for i, grp in enumerate(groups) for n in grp}
    deps: dict[int, set[int]] = {i: set() for i in range(len(groups))}
    for e in g.edges:
        a, b = group_of[e.source], group_of[e.target]
        if a != b:
            deps[a].add(b)
    order = {n.id: i for i, n in enumerate(g.nodes)}
    sorter = TopologicalSorter(deps)
    sorter.prepare()
    waves = []
    while sorter.is_active():
        ready = sorter.get_ready()
        waves.append(sorted((n for i in ready for n in groups[i]), key=order.get))
        sorter.done(*ready)
    return waves
