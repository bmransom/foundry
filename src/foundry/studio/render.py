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
import textwrap
import xml.etree.ElementTree as ET

from foundry.studio.load import element_ids
from foundry.studio.model import DesignModel, TargetRef

MIN_DOT_VERSION = (2, 42)
INSTALL_HINT = "install Graphviz: `brew install graphviz` (macOS) or `apt-get install graphviz` (Debian/Ubuntu)"

VIEW_KINDS = {
    "architecture": ("component", "interaction", "decision"),
    "data-model": ("entity", "field", "relationship"),
}

_FONT = "Helvetica,Arial,sans-serif"
_INK = "#1f2937"
_MUTED = "#6b7280"
_LINE = "#94a3b8"

# component kind -> node attributes
_COMPONENT_STYLE = {
    "service": 'shape=box, style="rounded,filled", fillcolor="#dbeafe", color="#3b82f6"',
    "module": 'shape=box, style="rounded,filled", fillcolor="#f1f5f9", color="#64748b"',
    "store": 'shape=cylinder, style="filled", fillcolor="#dcfce7", color="#16a34a"',
    "external": 'shape=box, style="rounded,dashed,filled", fillcolor="#ffffff", color="#64748b"',
}
_DECISION_STYLE = {
    "open": ("#fef3c7", "#d97706"),
    "accepted": ("#ecfccb", "#65a30d"),
    "superseded": ("#f3f4f6", "#9ca3af"),
}
_RELATIONSHIP_STYLE = {
    "has-one": 'arrowhead=normal',
    "has-many": 'arrowhead=crow',
    "references": 'arrowhead=vee, style=dashed',
}


class RendererError(RuntimeError):
    """`dot` is missing, too old, or failed; the message says how to fix it."""


def _q(text: str) -> str:
    """A DOT double-quoted string."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def _h(text: str) -> str:
    """Text inside an HTML-like DOT label."""
    return html.escape(text, quote=True)


def _wrapped(text: str, width: int = 26) -> str:
    """HTML-label text wrapped onto `<BR/>`-separated lines."""
    return "<BR/>".join(_h(line) for line in textwrap.wrap(text, width) or [""])


def _graph_header(name: str) -> list[str]:
    return [
        f"digraph {_q(name)} {{",
        f'  graph [rankdir=LR, bgcolor="transparent", pad=0.3, nodesep=0.35, ranksep=0.6, '
        f'fontname="{_FONT}"]',
        f'  node [fontname="{_FONT}", fontsize=11, fontcolor="{_INK}", penwidth=1.3, margin="0.18,0.08"]',
        f'  edge [fontname="{_FONT}", fontsize=9, fontcolor="{_MUTED}", color="{_LINE}", '
        f"arrowsize=0.7, penwidth=1.1]",
    ]


def _architecture(m: DesignModel) -> str:
    out = _graph_header(f"{m.feature} architecture")
    for c in m.components:
        label = f'<<B>{_h(c.name)}</B><BR/><FONT POINT-SIZE="9" COLOR="{_MUTED}">{_h(c.kind)}</FONT>>'
        out.append(f"  {_q(c.name)} [id={_q(f'component:{c.name}')}, label={label}, "
                   f"tooltip={_q(c.summary)}, {_COMPONENT_STYLE.get(c.kind, _COMPONENT_STYLE['module'])}]")
    for c in m.components:
        for i in c.interactions:
            out.append(f"  {_q(i.from_component)} -> {_q(i.to_component)} "
                       f"[id={_q(f'interaction:{i.from_component}->{i.to_component}')}, "
                       f"label={_q(i.label)}, tooltip={_q(f'{i.from_component} → {i.to_component}: {i.label}')}]")
    for d in m.decisions:
        fill, border = _DECISION_STYLE.get(d.status, _DECISION_STYLE["open"])
        label = (f'<<FONT POINT-SIZE="8" COLOR="{border}"><B>{_h(d.status.upper())}</B></FONT><BR/>'
                 f'{_wrapped(d.title)}>')
        node = f"decision:{d.id}"
        out.append(f"  {_q(node)} [id={_q(node)}, shape=note, style=filled, fillcolor={_q(fill)}, "
                   f"color={_q(border)}, fontsize=10, label={label}, tooltip={_q(d.title)}]")
        for a in d.affects:
            out.append(f"  {_q(node)} -> {_q(a)} [style=dashed, arrowhead=none, color={_q(border)}]")
    out.append("}")
    return "\n".join(out) + "\n"


def _data_model(m: DesignModel) -> str:
    out = _graph_header(f"{m.feature} data model")
    out.append("  node [shape=plain]")
    for e in m.entities:
        rows = [f'<TR><TD BGCOLOR="#1e40af" ALIGN="CENTER"><FONT COLOR="#ffffff"><B>{_h(e.name)}</B></FONT></TD></TR>']
        for f in e.fields:
            mark = "?" if f.optional else ""
            fid = f"field:{e.name}.{f.name}"
            rows.append(
                f'<TR><TD ALIGN="LEFT" PORT="{_h(f.name)}" ID="{_h(fid)}" '
                f'TOOLTIP="{_h(f"{f.name}{mark}: {f.type}")}">'
                f'{_h(f.name + mark)}  <FONT COLOR="{_MUTED}">{_h(f.type)}</FONT></TD></TR>')
        if not e.fields:
            rows.append(f'<TR><TD ALIGN="LEFT"><FONT COLOR="{_MUTED}"><I>no fields</I></FONT></TD></TR>')
        table = ('<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5" '
                 f'COLOR="#1e40af" BGCOLOR="#ffffff">{"".join(rows)}</TABLE>>')
        out.append(f"  {_q(e.name)} [id={_q(f'entity:{e.name}')}, label={table}, tooltip={_q(e.summary)}]")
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
