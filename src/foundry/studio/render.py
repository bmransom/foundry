"""The two views (design.md §Interfaces): `dot` lays them out, the page draws them.

`to_dot` describes each view as fixed-size boxes (one per design card) and labelled edges,
so the Graphviz `dot` layout leaves room for exactly the design card the page will draw;
`layout` runs `dot -Tjson0` and returns design-card centers plus the geometry and content to
paint. Drawing in the browser is what lets the engineer drag design cards, pan, and zoom.
Every clickable element carries its element id — a design card, a row inside one, or an
edge.
"""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess

from foundry.studio.focus import focus_set, focus_tiers, node_of
from foundry.studio.tree import decorations
from foundry.studio.graph import to_graph
from foundry.studio.load import element_ids
from foundry.studio.model import Component, DesignModel, Entity, TargetRef

MIN_DOT_VERSION = (2, 42)
INSTALL_HINT = "install Graphviz: `brew install graphviz` (macOS) or `apt-get install graphviz` (Debian/Ubuntu)"

VIEW_KINDS = {
    "architecture": ("component", "interaction", "decision"),
    "data-model": ("entity", "field", "relationship"),
}

# Card geometry in px (= Graphviz points). The page draws with these same numbers.
GEOMETRY = {"pad": 12, "header": 52, "entity_header": 36, "row": 26, "foot": 6, "min_w": 140}
# Generous average glyph widths for estimating text extents (the page widens a design card whose
# text still overflows).
_CHAR = {"title": 7.8, "body": 7.0, "small": 6.4, "mono": 7.0}


class RendererError(RuntimeError):
    """`dot` is missing, too old, or failed; the message says how to fix it."""


def _q(text: str) -> str:
    """A DOT double-quoted string."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _text_w(text: str, kind: str) -> float:
    return len(text) * _CHAR[kind]


def _decisions_for(m: DesignModel, card_id: str) -> list:
    """Every decision affecting this design card or one of its fields: a decision shows on each design card
    it affects, and the copies are one element."""
    return [d for d in m.decisions if any(a == card_id or node_of(a) == card_id for a in d.affects)]


def _decision_rows(decisions: list) -> list[dict]:
    return [{"id": f"decision:{d.id}", "label": d.id, "status": d.status, "tooltip": d.title} for d in decisions]


BADGES = {"A": "Added", "M": "Modified", "D": "Removed", "U": "Uses", "I": "Impact"}  # the decoration words (tree.decorations)


def _finish(card: dict, tier: str | None, change: str | None, extra_w: float, letter: str | None = None) -> dict:
    badge = BADGES.get(letter)
    card.update(tier=tier, change=change if tier in ("change", "context") else None, badge=badge)
    card["w"] = round(max(card["w"], extra_w + (_text_w(badge, "small") + 28 if badge else 0)))
    return card


def _component_card(c: Component, m: DesignModel, tier: str | None, change: str | None, letter: str | None = None) -> dict:
    g = GEOMETRY
    rows = _decision_rows(_decisions_for(m, f"component:{c.name}"))
    title_w = _text_w(c.name, "title") + 2 * g["pad"]
    w = max(g["min_w"], title_w, _text_w(c.kind, "small") + 2 * g["pad"],
            *(_text_w(r["label"], "small") + 2 * g["pad"] + 28 for r in rows))
    h = g["header"] + len(rows) * g["row"] + (g["foot"] if rows else 0)
    card = {"id": f"component:{c.name}", "title": c.name, "subtitle": c.kind, "style": c.kind,
            "tooltip": c.summary, "context": c.context, "rows": rows, "w": w, "h": h}
    return _finish(card, tier, change, title_w, letter)


def _entity_card(e: Entity, m: DesignModel, tier: str | None, change: str | None, letter: str | None = None) -> dict:
    g = GEOMETRY
    rows = [{"id": f"field:{e.name}.{f.name}", "label": f.name + ("?" if f.optional else ""), "detail": f.type,
             "tooltip": f"{f.name}{'?' if f.optional else ''}: {f.type}"} for f in e.fields]
    rows += _decision_rows(_decisions_for(m, f"entity:{e.name}"))
    title_w = _text_w(e.name, "title") + 2 * g["pad"]
    w = max(g["min_w"], title_w,
            *(_text_w(r["label"], "body") + 24 + _text_w(r.get("detail", ""), "mono") + 2 * g["pad"] for r in rows))
    h = g["entity_header"] + len(rows) * g["row"] + (g["foot"] if rows else 0)
    card = {"id": f"entity:{e.name}", "title": e.name, "subtitle": "", "style": "entity",
            "tooltip": e.summary, "context": e.context, "rows": rows, "w": w, "h": h}
    return _finish(card, tier, change, title_w, letter)


def _cards(m: DesignModel, kind: str) -> list[dict]:
    t, fs, deco = focus_tiers(m, kind), focus_set(m), decorations(m)
    if kind == "architecture":
        cards = [_component_card(c, m, t.get(f"component:{c.name}"), fs.get(f"component:{c.name}"), deco.get(f"component:{c.name}"))
                 for c in m.components]
        # A decision that affects no component gets a design card of its own, so every decision is
        # clickable here (one that affects entities also shows on their data-model design cards).
        for d in m.decisions:
            if not any(a.startswith("component:") for a in d.affects):
                cards.append({"id": f"decision:{d.id}", "title": d.id, "subtitle": "decision", "style": "decision",
                              "status": d.status, "tooltip": d.title, "context": None, "rows": [], "tier": None,
                              "change": None, "badge": None,
                              "w": round(max(GEOMETRY["min_w"], _text_w(d.id, "title") + 2 * GEOMETRY["pad"])),
                              "h": GEOMETRY["header"]})
        return cards
    if kind == "data-model":
        return [_entity_card(e, m, t.get(f"entity:{e.name}"), fs.get(f"entity:{e.name}"), deco.get(f"entity:{e.name}")) for e in m.entities]
    raise ValueError(f"unknown view kind '{kind}' (architecture | data-model)")


def _edges(m: DesignModel, kind: str) -> list[dict]:
    """The view's edges, read off its graph (graph.py is the one topology)."""
    return [{"id": e.id, "from": e.source, "to": e.target, "label": e.label, "kind": e.kind, "from_row": e.source_row}
            for e in to_graph(m, kind).edges]


def to_dot(m: DesignModel, kind: str) -> str:
    """The layout graph for one view: a fixed-size box per design card, labelled edges, and one
    cluster per bounded context."""
    return _dot(kind, _cards(m, kind), _edges(m, kind))


def _dot(kind: str, cards: list[dict], edges: list[dict]) -> str:
    out = [
        f"digraph {_q(kind)} {{",
        '  graph [rankdir=LR, nodesep=0.45, ranksep=1.0, pad=0.25, fontname="Helvetica", fontsize=12]',
        '  node [shape=box, fixedsize=true, label=""]',
        '  edge [fontname="Helvetica", fontsize=11]',
    ]
    groups: dict[str, list[str]] = {}
    for card in cards:
        line = (f"  {_q(card['id'])} [id={_q(card['id'])}, "
                f"width={card['w'] / 72:.3f}, height={card['h'] / 72:.3f}]")
        if card["context"]:
            groups.setdefault(card["context"], []).append(line)
        else:
            out.append(line)
    # rankdir=LR stacks disconnected clusters bottom-up; emit in reverse so the first-seen
    # context lands on top.
    for n, (ctx, lines) in enumerate(reversed(groups.items())):
        out.append(f'  subgraph "cluster_{n}" {{')
        out.append(f"    label={_q(ctx)}; margin=16")
        out.extend("  " + line for line in lines)
        out.append("  }")
    for e in edges:
        out.append(f"  {_q(e['from'])} -> {_q(e['to'])} [id={_q(e['id'])}, label={_q(e['label'])}]")
    out.append("}")
    return "\n".join(out) + "\n"


@functools.lru_cache(maxsize=4)
def _dot_version(binary: str) -> tuple[int, ...]:
    proc = subprocess.run([binary, "-V"], capture_output=True, text=True, timeout=10)
    match = re.search(r"version (\d+)\.(\d+)(?:\.(\d+))?", proc.stderr + proc.stdout)
    if not match:
        raise RendererError(f"cannot read the Graphviz version from `{binary} -V`; {INSTALL_HINT}")
    return tuple(int(g) for g in match.groups() if g is not None)


def run_dot(dot: str, fmt: str = "json0") -> str:
    """Run the system `dot`; raise RendererError when it is missing, too old, or fails."""
    binary = shutil.which("dot")
    if binary is None:
        raise RendererError(f"Graphviz `dot` not found on PATH; {INSTALL_HINT}")
    version = _dot_version(binary)
    if version[:2] < MIN_DOT_VERSION:
        found = ".".join(map(str, version))
        raise RendererError(f"Graphviz {found} is older than {'.'.join(map(str, MIN_DOT_VERSION))}; {INSTALL_HINT}")
    proc = subprocess.run([binary, f"-T{fmt}"], input=dot, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise RendererError(f"dot failed: {proc.stderr.strip()}")
    return proc.stdout


def layout(m: DesignModel, kind: str, scope: str = "system") -> dict:
    """One view, laid out: design cards (center x/y, w/h, title, rows, tier), edges, and context
    groups; px with y growing downward. `scope="focus"` keeps only a feature's tiered design cards
    (change, impact, context) and lays out just those; without a base it equals "system"."""
    if scope not in ("system", "focus"):
        raise ValueError(f"unknown scope '{scope}' (system | focus)")
    cards, edges = _cards(m, kind), _edges(m, kind)
    if scope == "focus" and any(c["tier"] for c in cards):
        cards = [c for c in cards if c["tier"]]
        keep = {c["id"] for c in cards}
        edges = [e for e in edges if e["from"] in keep and e["to"] in keep]
    graph = json.loads(run_dot(_dot(kind, cards, edges)))
    height = float(graph["bb"].split(",")[3])
    centers = {}
    for obj in graph.get("objects", []):
        if "pos" in obj and "id" in obj:
            x, y = (float(v) for v in obj["pos"].split(","))
            centers[obj["id"]] = (round(x, 1), round(height - y, 1))
    for card in cards:
        card["x"], card["y"] = centers[card["id"]]
    groups: dict[str, list[str]] = {}
    for card in cards:
        if card["context"]:
            groups.setdefault(card["context"], []).append(card["id"])
    return {
        "kind": kind, "scope": scope, "geometry": GEOMETRY, "nodes": cards, "edges": edges,
        "groups": [{"label": label, "members": members} for label, members in groups.items()],
    }


def layout_anchor_ids(lay: dict) -> set[str]:
    """Every element id the drawn view can be clicked on: design cards, their rows, edges."""
    ids = {n["id"] for n in lay["nodes"]} | {e["id"] for e in lay["edges"]}
    return ids | {r["id"] for n in lay["nodes"] for r in n["rows"]}


def view_anchor_ids(m: DesignModel, kind: str) -> set[str]:
    """The element ids clickable in one view (design.md §Element ids)."""
    kinds = VIEW_KINDS[kind]
    return {eid for eid in element_ids(m) if TargetRef.parse(eid).kind in kinds}


def missing_anchors(m: DesignModel, kind: str, lay: dict) -> set[str]:
    """The view's clickable element ids absent from its layout — empty when all are placed."""
    return view_anchor_ids(m, kind) - layout_anchor_ids(lay)
