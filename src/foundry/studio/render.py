"""The two Graphviz views (design.md §Interfaces): `to_dot` builds styled DOT, `render_svg`
runs the system `dot`.

Every clickable model element carries its element id as the DOT `id`, so the SVG node the
engineer clicks *is* the comment anchor. Field cells are HTML-label `<TD>`s: Graphviz emits
their `ID` only alongside a `TOOLTIP`, prefixed `a_` — `render_svg` strips that prefix.
"""

from __future__ import annotations

import functools
import html
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

from foundry.studio.load import element_ids
from foundry.studio.model import DesignModel, TargetRef

MIN_DOT_VERSION = (2, 42)
INSTALL_HINT = "install Graphviz: `brew install graphviz` (macOS) or `apt-get install graphviz` (Debian/Ubuntu)"

VIEW_KINDS = {
    "architecture": ("component", "interaction", "decision"),
    "data-model": ("entity", "field", "relationship"),
}

# Slate palette (Astro UXDS-style cool neutrals): ink + gray-blue lines, no hue in the
# diagram itself. State is carried by form (dashed = open decision); the page draws
# selection and open-comment pins on top in its own tokens. These exact values are the
# light theme; page.html re-maps each to a `--d-<name>` token, so the diagrams follow dark
# mode (DIAGRAM_PALETTE is that contract).
_FONT = "Helvetica,Arial,sans-serif"
_MONO = "Menlo,Consolas,DejaVu Sans Mono,monospace"
TYPE_CELL = "~type"  # suffix of a field's type-cell id; the page treats it as the field
_INK = "#24272b"
_MUTED = "#5a6069"
_LINE = "#9aa4b1"
_BORDER = "#c9d0d9"
_SOFT = "#f3f5f8"
_PAPER = "#ffffff"
_CLUSTER_FILL = "#f8f9fb"
_CLUSTER_LINE = "#e1e6ec"
DIAGRAM_PALETTE = {
    "ink": _INK, "muted": _MUTED, "line": _LINE, "border": _BORDER, "soft": _SOFT, "paper": _PAPER,
    "cluster-fill": _CLUSTER_FILL, "cluster-line": _CLUSTER_LINE,
}

# component kind -> node attributes
_COMPONENT_STYLE = {
    "service": f'shape=box, style="rounded,filled", fillcolor="{_SOFT}", color="{_LINE}", penwidth=1.4',
    "module": f'shape=box, style="rounded,filled", fillcolor="{_PAPER}", color="{_LINE}"',
    "store": f'shape=cylinder, style="filled", fillcolor="{_PAPER}", color="{_LINE}"',
    "external": f'shape=box, style="rounded,dashed,filled", fillcolor="{_PAPER}", color="{_LINE}"',
}
# decision status -> (fill, border, text); open also draws dashed (see _decision_node)
_DECISION_STYLE = {
    "open": (_PAPER, _MUTED, _INK),
    "accepted": (_SOFT, _BORDER, _MUTED),
    "superseded": (_PAPER, _CLUSTER_LINE, _LINE),
}
_RELATIONSHIP_STYLE = {
    "has-one": "arrowhead=normal",
    "has-many": "arrowhead=crow",
    "references": "arrowhead=vee, style=dashed",
}


class RendererError(RuntimeError):
    """`dot` is missing, too old, or failed; the message says how to fix it."""


def _q(text: str) -> str:
    """A DOT double-quoted string."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _h(text: str) -> str:
    """Text inside an HTML-like DOT label."""
    return html.escape(text, quote=True)


def _graph_header(name: str) -> list[str]:
    return [
        f"digraph {_q(name)} {{",
        f'  graph [rankdir=LR, bgcolor="transparent", pad=0.35, nodesep=0.4, ranksep=0.55, '
        f'fontname="{_FONT}", fontsize=11, fontcolor="{_MUTED}", labeljust=l]',
        f'  node [fontname="{_FONT}", fontsize=11, fontcolor="{_INK}", penwidth=1.0, margin="0.16,0.08"]',
        f'  edge [fontname="{_FONT}", fontsize=9, fontcolor="{_MUTED}", color="{_LINE}", '
        f"arrowsize=0.6, penwidth=1.0]",
    ]


def _grouped(items, context_of, lines_of) -> list[str]:
    """Node lines, each bounded context wrapped in a labelled cluster (first-seen order)."""
    out: list[str] = []
    groups: dict[str, list[str]] = {}
    for item in items:
        ctx = context_of(item)
        if ctx:
            groups.setdefault(ctx, []).extend(lines_of(item))
        else:
            out.extend(lines_of(item))
    # rankdir=LR stacks disconnected clusters bottom-up; emit in reverse so the first-seen
    # context reads first (top).
    for n, (ctx, lines) in enumerate(reversed(groups.items())):
        out.append(f'  subgraph "cluster_{n}" {{')
        out.append(f'    label={_q(ctx)}; style="rounded,filled"; fillcolor="{_CLUSTER_FILL}"; '
                   f'color="{_CLUSTER_LINE}"; margin=14')
        out.extend("  " + line for line in lines)
        out.append("  }")
    return out


def _architecture(m: DesignModel) -> str:
    out = _graph_header(f"{m.feature} architecture")
    decisions_at: dict[str, list] = {}
    for d in m.decisions:
        if d.affects:
            decisions_at.setdefault(d.affects[0], []).append(d)

    def component_lines(c) -> list[str]:
        label = f'<<B>{_h(c.name)}</B><BR/><FONT POINT-SIZE="9" COLOR="{_MUTED}">{_h(c.kind)}</FONT>>'
        lines = [f"  {_q(c.name)} [id={_q(f'component:{c.name}')}, label={label}, "
                 f"tooltip={_q(c.summary)}, {_COMPONENT_STYLE.get(c.kind, _COMPONENT_STYLE['module'])}]"]
        # A decision is a small marker in its first affected component's column (and cluster).
        for d in decisions_at.get(c.name, []):
            lines.append(_decision_node(d))
            lines.append(f"  {{ rank=same; {_q(f'decision:{d.id}')}; {_q(c.name)} }}")
        return lines

    out.extend(_grouped(m.components, lambda c: c.context, component_lines))
    for d in m.decisions:
        if not d.affects:
            out.append(_decision_node(d))
    for c in m.components:
        for i in c.interactions:
            out.append(f"  {_q(i.from_component)} -> {_q(i.to_component)} "
                       f"[id={_q(f'interaction:{i.from_component}->{i.to_component}')}, "
                       f"label={_q(i.label)}, tooltip={_q(f'{i.from_component} → {i.to_component}: {i.label}')}]")
    for d in m.decisions:
        _, border, _ = _DECISION_STYLE.get(d.status, _DECISION_STYLE["open"])
        for n, a in enumerate(d.affects):
            out.append(f"  {_q(f'decision:{d.id}')} -> {_q(a)} [style=dotted, arrowhead=none, "
                       f"color={_q(border)}{', constraint=false' if n else ''}]")
    out.append("}")
    return "\n".join(out) + "\n"


def _decision_node(d) -> str:
    """State in form, not color: an open decision is dashed, an accepted one solid, a
    superseded one struck through."""
    fill, border, text = _DECISION_STYLE.get(d.status, _DECISION_STYLE["open"])
    node = f"decision:{d.id}"
    style = "rounded,dashed,filled" if d.status == "open" else "rounded,filled"
    label = f"<<S>{_h(d.id)}</S>>" if d.status == "superseded" else _q(d.id)
    return (f"  {_q(node)} [id={_q(node)}, label={label}, shape=box, style={_q(style)}, "
            f"fillcolor={_q(fill)}, color={_q(border)}, fontcolor={_q(text)}, fontsize=9, "
            f'height=0.22, margin="0.08,0.02", tooltip={_q(f"{d.status}: {d.title}")}]')


def _data_model(m: DesignModel) -> str:
    out = _graph_header(f"{m.feature} data model")
    out.append("  node [shape=plain]")

    def entity_lines(e) -> list[str]:
        rows = [f'<TR><TD COLSPAN="2" BGCOLOR="{_SOFT}" ALIGN="LEFT" CELLPADDING="6"><B>{_h(e.name)}</B></TD></TR>']
        for f in e.fields:
            mark = "?" if f.optional else ""
            fid = f"field:{e.name}.{f.name}"
            tip = _h(f"{f.name}{mark}: {f.type}")
            rows.append(
                f'<TR><TD ALIGN="LEFT" ID="{_h(fid)}" TOOLTIP="{tip}">{_h(f.name + mark)}</TD>'
                f'<TD ALIGN="RIGHT" PORT="{_h(f.name)}" ID="{_h(fid)}{TYPE_CELL}" TOOLTIP="{tip}">'
                f'<FONT FACE="{_MONO}" POINT-SIZE="9" COLOR="{_MUTED}">{_h(f.type)}</FONT></TD></TR>')
        table = ('<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="4" '
                 f'COLOR="{_BORDER}" BGCOLOR="{_PAPER}">{"".join(rows)}</TABLE>>')
        return [f"  {_q(e.name)} [id={_q(f'entity:{e.name}')}, label={table}, tooltip={_q(e.summary)}]"]

    out.extend(_grouped(m.entities, lambda e: e.context, entity_lines))
    for e in m.entities:
        ports = {f.name for f in e.fields}
        for r in e.relationships:
            tail = f"{_q(e.name)}:{_q(r.label)}" if r.label in ports else _q(e.name)
            out.append(f"  {tail} -> {_q(r.to_entity)} [id={_q(f'relationship:{e.name}.{r.label}')}, "
                       f"label={_q(r.label)}, {_RELATIONSHIP_STYLE.get(r.kind, '')}, "
                       f"tooltip={_q(f'{e.name}.{r.label} {r.kind} {r.to_entity}')}]")
    out.append("}")
    return "\n".join(out) + "\n"


def to_dot(m: DesignModel, kind: str) -> str:
    """The styled Graphviz source for one view."""
    if kind == "architecture":
        return _architecture(m)
    if kind == "data-model":
        return _data_model(m)
    raise ValueError(f"unknown view kind '{kind}' (architecture | data-model)")


@functools.lru_cache(maxsize=4)
def _dot_version(binary: str) -> tuple[int, ...]:
    proc = subprocess.run([binary, "-V"], capture_output=True, text=True, timeout=10)
    match = re.search(r"version (\d+)\.(\d+)(?:\.(\d+))?", proc.stderr + proc.stdout)
    if not match:
        raise RendererError(f"cannot read the Graphviz version from `{binary} -V`; {INSTALL_HINT}")
    return tuple(int(g) for g in match.groups() if g is not None)


_ID = re.compile(r'\bid="([^"]*)"')
_PREFIXED_ID = re.compile(r'\bid="a_([^"]*)"')


def render_svg(dot: str) -> str:
    """Run `dot -Tsvg`; return the embeddable `<svg>` element.

    Graphviz wraps a tooltip-carrying element in a `<g id="a_<id>">`. Where the element
    itself has no id — an HTML-label field cell — the prefix is stripped so the cell carries
    its element id; elsewhere the wrapper keeps `a_`, so no id repeats.
    """
    binary = shutil.which("dot")
    if binary is None:
        raise RendererError(f"Graphviz `dot` not found on PATH; {INSTALL_HINT}")
    version = _dot_version(binary)
    if version[:2] < MIN_DOT_VERSION:
        found = ".".join(map(str, version))
        raise RendererError(f"Graphviz {found} is older than {'.'.join(map(str, MIN_DOT_VERSION))}; {INSTALL_HINT}")
    proc = subprocess.run([binary, "-Tsvg"], input=dot, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        raise RendererError(f"dot failed: {proc.stderr.strip()}")
    svg = proc.stdout[proc.stdout.find("<svg"):]
    present = set(_ID.findall(svg))
    return _PREFIXED_ID.sub(lambda m: m.group(0) if m.group(1) in present else f'id="{m.group(1)}"', svg)


def view_anchor_ids(m: DesignModel, kind: str) -> set[str]:
    """The element ids clickable in one view (design.md §Element ids)."""
    kinds = VIEW_KINDS[kind]
    return {eid for eid in element_ids(m) if TargetRef.parse(eid).kind in kinds}


def missing_anchors(m: DesignModel, kind: str, svg: str) -> set[str]:
    """The view's clickable element ids absent from its SVG — empty when every element is clickable."""
    present = {el.get("id") for el in ET.fromstring(svg).iter() if el.get("id")}
    return view_anchor_ids(m, kind) - present
