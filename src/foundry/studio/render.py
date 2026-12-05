"""The two views (design.md §Interfaces): `dot` lays them out, the page draws them.

`to_dot` describes each view as fixed-size boxes (one per card) and labelled edges, so the
Graphviz `dot` layout leaves room for exactly the card the page will draw; `layout` runs
`dot -Tjson0` and returns card centers plus the geometry and content to paint. Drawing in
the browser is what lets the engineer drag cards, pan, and zoom. Every clickable element
carries its element id — a card, a row inside a card, or an edge.
"""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess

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
# Generous average glyph widths for estimating text extents (the page widens a card whose
# text still overflows).
_CHAR = {"title": 7.8, "body": 7.0, "small": 6.4, "mono": 7.0}


class RendererError(RuntimeError):
    """`dot` is missing, too old, or failed; the message says how to fix it."""


def _q(text: str) -> str:
    """A DOT double-quoted string."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _text_w(text: str, kind: str) -> float:
    return len(text) * _CHAR[kind]


def _decisions_by_card(m: DesignModel) -> dict[str, list]:
    """Each decision rides in the card of its first affected component."""
    out: dict[str, list] = {}
    for d in m.decisions:
        if d.affects:
            out.setdefault(d.affects[0], []).append(d)
    return out


def _component_card(c: Component, decisions: list) -> dict:
    g = GEOMETRY
    rows = [{"id": f"decision:{d.id}", "label": d.id, "status": d.status, "tooltip": d.title} for d in decisions]
    w = max(g["min_w"], _text_w(c.name, "title") + 2 * g["pad"], _text_w(c.kind, "small") + 2 * g["pad"],
            *(_text_w(r["label"], "small") + 2 * g["pad"] + 28 for r in rows))
    h = g["header"] + len(rows) * g["row"] + (g["foot"] if rows else 0)
    return {"id": f"component:{c.name}", "title": c.name, "subtitle": c.kind, "style": c.kind,
            "tooltip": c.summary, "context": c.context, "rows": rows, "w": round(w), "h": h}


def _entity_card(e: Entity) -> dict:
    g = GEOMETRY
    rows = [{"id": f"field:{e.name}.{f.name}", "label": f.name + ("?" if f.optional else ""), "detail": f.type,
             "tooltip": f"{f.name}{'?' if f.optional else ''}: {f.type}"} for f in e.fields]
    w = max(g["min_w"], _text_w(e.name, "title") + 2 * g["pad"],
            *(_text_w(r["label"], "body") + 24 + _text_w(r["detail"], "mono") + 2 * g["pad"] for r in rows))
    h = g["entity_header"] + len(rows) * g["row"] + (g["foot"] if rows else 0)
    return {"id": f"entity:{e.name}", "title": e.name, "subtitle": "", "style": "entity",
            "tooltip": e.summary, "context": e.context, "rows": rows, "w": round(w), "h": h}


def _cards(m: DesignModel, kind: str) -> list[dict]:
    if kind == "architecture":
        by_card = _decisions_by_card(m)
        cards = [_component_card(c, by_card.get(c.name, [])) for c in m.components]
        # A decision that affects nothing gets a card of its own.
        for d in m.decisions:
            if not d.affects:
                cards.append({"id": f"decision:{d.id}", "title": d.id, "subtitle": "decision", "style": "decision",
                              "status": d.status, "tooltip": d.title, "context": None, "rows": [],
                              "w": round(max(GEOMETRY["min_w"], _text_w(d.id, "title") + 2 * GEOMETRY["pad"])),
                              "h": GEOMETRY["header"]})
        return cards
    if kind == "data-model":
        return [_entity_card(e) for e in m.entities]
    raise ValueError(f"unknown view kind '{kind}' (architecture | data-model)")


def _edges(m: DesignModel, kind: str) -> list[dict]:
    if kind == "architecture":
        return [{"id": f"interaction:{i.from_component}->{i.to_component}", "from": f"component:{i.from_component}",
                 "to": f"component:{i.to_component}", "label": i.label, "kind": "interaction", "from_row": None}
                for c in m.components for i in c.interactions]
    out = []
    for e in m.entities:
        fields = {f.name for f in e.fields}
        for r in e.relationships:
            out.append({"id": f"relationship:{e.name}.{r.label}", "from": f"entity:{e.name}",
                        "to": f"entity:{r.to_entity}", "label": r.label, "kind": r.kind,
                        "from_row": f"field:{e.name}.{r.label}" if r.label in fields else None})
    return out


def to_dot(m: DesignModel, kind: str) -> str:
    """The layout graph for one view: a fixed-size box per card, labelled edges, and one
    cluster per bounded context."""
    cards = _cards(m, kind)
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
    for e in _edges(m, kind):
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


def layout(m: DesignModel, kind: str) -> dict:
    """One view, laid out: cards (center x/y, w/h, title, rows), edges, and context groups.
    Coordinates are px with y growing downward."""
    cards = _cards(m, kind)
    graph = json.loads(run_dot(to_dot(m, kind)))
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
        "kind": kind, "geometry": GEOMETRY, "nodes": cards, "edges": _edges(m, kind),
        "groups": [{"label": label, "members": members} for label, members in groups.items()],
    }


def layout_anchor_ids(lay: dict) -> set[str]:
    """Every element id the drawn view can be clicked on: cards, their rows, edges."""
    ids = {n["id"] for n in lay["nodes"]} | {e["id"] for e in lay["edges"]}
    return ids | {r["id"] for n in lay["nodes"] for r in n["rows"]}


def view_anchor_ids(m: DesignModel, kind: str) -> set[str]:
    """The element ids clickable in one view (design.md §Element ids)."""
    kinds = VIEW_KINDS[kind]
    return {eid for eid in element_ids(m) if TargetRef.parse(eid).kind in kinds}


def missing_anchors(m: DesignModel, kind: str, lay: dict) -> set[str]:
    """The view's clickable element ids absent from its layout — empty when all are placed."""
    return view_anchor_ids(m, kind) - layout_anchor_ids(lay)
