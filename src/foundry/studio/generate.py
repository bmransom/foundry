"""Compile the design model to the spec blocks it owns (spec-studio US-4; design.md
§Interfaces `generate_specs`).

A spec file is hand-written except for its **generated blocks**: the text between
`<!-- generated:<name> · … -->` and `<!-- /generated:<name> -->`. `write_specs` rewrites
those bodies and nothing else (AC-4.3); `drift` lists the blocks whose text no longer
matches the model, for the punch list and the gate (AC-4.4). A feature whose spec files
carry no markers has never been generated, so it cannot drift.
"""

from __future__ import annotations

import os
import re
import textwrap
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from foundry.studio.focus import focus_set
from foundry.studio.model import Component, DesignModel, Entity, ModelError

FILES = ("requirements.md", "design.md", "tasks.md")
WIDTH = 90
_ANY_MARKER = re.compile(r"^<!-- generated:[a-z0-9-]+", re.M)
_BACKTICK = re.compile(r"`([^`]+)`")
_WORD_TERM = re.compile(r"[A-Za-z][A-Za-z ]+$")  # a word-like phrase, not a path or a command


@dataclass(frozen=True)
class GeneratedBlock:
    file: str  # requirements.md | design.md
    name: str  # unique per file
    body: str  # the markdown between the markers, ending in a newline


@dataclass(frozen=True)
class SpecBundle:
    feature: str
    blocks: tuple[GeneratedBlock, ...]


@dataclass(frozen=True)
class VocabularyFlag:
    term: str
    where: str  # the element id whose text uses it


class GenerateError(Exception):
    """A spec file lacks a block's markers; nothing was written."""


# ── the blocks ───────────────────────────────────────────────────────────────────────


def _wrap(text: str, rest: str = "") -> str:
    return textwrap.fill(text, width=WIDTH, subsequent_indent=rest, break_long_words=False, break_on_hyphens=False)


def _functional(m: DesignModel) -> str:
    by_story: dict[str | None, list] = {}
    for r in m.requirements:
        if r.kind == "functional":
            by_story.setdefault(r.story, []).append(r)
    parts = []
    for s in m.stories:
        lines = [f"### {s.id} {s.title}"]
        if s.summary:
            lines.append(_wrap(s.summary))
        lines += [_wrap(f"- {r.id} {r.statement}", rest="  ") for r in by_story.get(s.id, [])]
        parts.append("\n".join(lines))
    return "\n\n".join(parts) + "\n"


def _non_functional(m: DesignModel) -> str:
    lines = []
    for r in m.requirements:
        if r.kind == "non-functional":
            name = f"**{r.title}** " if r.title else ""
            lines.append(_wrap(f"- {r.id} {name}({r.category}) — {r.statement}", rest="  "))
    return "\n".join(lines) + "\n" if lines else "None.\n"


def _ids(names: list[str], prefix: str) -> dict[str, str]:
    """A Mermaid-safe, unique id per name."""
    out: dict[str, str] = {}
    for name in names:
        base = prefix + re.sub(r"\W", "_", name)
        mid, n = base, 2
        while mid in out.values():
            mid, n = f"{base}_{n}", n + 1
        out[name] = mid
    return out


def _quote(label: str) -> str:
    """A quoted Mermaid label; entity codes keep `"` and `<…>` (read as HTML) literal."""
    return '"' + label.replace('"', "#quot;").replace("<", "#lt;").replace(">", "#gt;") + '"'


def _scope(m: DesignModel, kind: str, elements: list, targets) -> tuple[list[str], dict[str, str]]:
    """(names in the diagram, base name -> `modify` | `remove` | `use`). A system model draws
    every element; a feature draws its own, the base ones it touches, and the ones its own reach."""
    names = [e.name for e in elements]
    if m.system is None:
        return names, {}
    fs = focus_set(m)
    change = {n: fs.get(f"{kind}:{n}") for n in names}
    inside = {n for n, c in change.items() if c}
    reached = {t for e in elements if change[e.name] == "new" for t in targets(e)}
    if kind == "component":
        reached |= {i.to_component for t in m.touches for i in t.interactions}
    keep = [n for n in names if n in inside or n in reached]  # model order: sets iterate per-process
    marks = {n: (change[n] if change[n] in ("modify", "remove") else "use") for n in keep if change[n] != "new"}
    return keep, marks


_SHAPES = {"service": ("(", ")"), "module": ("[", "]"), "store": ("[(", ")]"), "external": ("([", "])")}


_CLASSES = {"modify": "modified", "remove": "removed", "use": "base"}


def _architecture(m: DesignModel) -> str:
    comps: dict[str, Component] = {c.name: c for c in m.components}
    names, marks = _scope(m, "component", list(comps.values()), lambda c: [i.to_component for i in c.interactions])
    ids = _ids(names, "c_")
    groups: dict[str | None, list[str]] = {}
    for n in names:
        groups.setdefault(comps[n].context, []).append(n)
    gids = _ids([g for g in groups if g], "g_")
    lines = ["```mermaid", "flowchart LR"]

    def node(n: str, indent: str) -> str:
        left, right = _SHAPES[comps[n].kind]
        return f"{indent}{ids[n]}{left}{_quote(n)}{right}"

    lines += [node(n, "  ") for n in groups.get(None, [])]
    for g, members in groups.items():
        if g:
            lines += [f"  subgraph {gids[g]}[{_quote(g)}]", *[node(n, "    ") for n in members], "  end"]
    keep = set(names)
    for c in comps.values():
        for i in c.interactions:
            if c.name in keep and i.to_component in keep:
                lines.append(f"  {ids[c.name]} -->|{_quote(i.label)}| {ids[i.to_component]}")
    removes = "remove" in marks.values()
    if marks:
        lines += ["  classDef modified stroke-width:3px", "  classDef base stroke-dasharray:4 3"]
        if removes:
            lines.append("  classDef removed stroke:#cf222e,stroke-dasharray:4 3")
        lines += [f"  class {ids[n]} {_CLASSES[c]}" for n, c in marks.items()]
    lines.append("```")
    if m.system is not None:
        lines.append(_wrap("Solid: this feature's components. Thick border: existing ones it modifies. "
                           "Dashed: existing ones it uses or reaches."
                           + (" Red, dashed: existing ones it removes." if removes else "")))
    return "\n".join(lines) + "\n"


_ARROWS = {"has-many": '"1" *-- "*"', "has-one": '"1" *-- "1"', "references": "-->", "depends-on": "..>"}


def _class_model(m: DesignModel) -> str:
    ents: dict[str, Entity] = {e.name: e for e in m.entities}
    names, marks = _scope(m, "entity", list(ents.values()), lambda e: [r.to_entity for r in e.relationships])
    ids = _ids(names, "")
    lines = ["```mermaid", "classDiagram"]
    lines += [f"  class {ids[n]}" for n in names]
    lines += [f"  <<{ {'modify': 'modified', 'remove': 'removed'}.get(c, 'existing') }>> {ids[n]}"
              for n, c in marks.items()]
    keep = set(names)
    for e in ents.values():
        for r in e.relationships:
            if e.name in keep and r.to_entity in keep:
                label = f" : {r.label}" if r.label else ""
                lines.append(f"  {ids[e.name]} {_ARROWS[r.kind]} {ids[r.to_entity]}{label}")
    lines.append("```")
    return "\n".join(lines) + "\n"


def generate_specs(model: DesignModel) -> SpecBundle:
    """The blocks the model owns, derived on every call (never stored)."""
    return SpecBundle(model.feature, (
        GeneratedBlock("requirements.md", "functional-requirements", _functional(model)),
        GeneratedBlock("requirements.md", "non-functional-requirements", _non_functional(model)),
        GeneratedBlock("design.md", "architecture", _architecture(model)),
        GeneratedBlock("design.md", "class-model", _class_model(model)),
    ))


# ── the files ────────────────────────────────────────────────────────────────────────


def _open(name: str) -> str:
    return f"<!-- generated:{name} · edit design-model.toml, not this block -->"


def _close(name: str) -> str:
    return f"<!-- /generated:{name} -->"


def _span(text: str, name: str) -> tuple[int, int] | None:
    """The (start, end) offsets of block `name`'s body in `text`, or None."""
    start = re.search(rf"^<!-- generated:{re.escape(name)}(?![a-z0-9-])[^\n]*-->\n", text, re.M)
    if not start:
        return None
    end = re.compile(rf"^{re.escape(_close(name))}[ \t]*$", re.M).search(text, start.end())
    return (start.end(), end.start()) if end else None


def marker_line(path: Path, name: str) -> int | None:
    """The 1-based line of block `name`'s opening marker in `path`."""
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    span = _span(text, name)
    return text.count("\n", 0, span[0]) if span else None


def _fenced(block: GeneratedBlock) -> str:
    return f"{_open(block.name)}\n{block.body}{_close(block.name)}\n"


def _skeleton(feature: str, file: str, blocks: dict[str, GeneratedBlock]) -> str:
    head = f"> **Status:** Backlog ({date.today().isoformat()}) — tracked on the [board](../../ROADMAP.md).\n\n"
    if file == "requirements.md":
        return (head + f"# {feature} — requirements\n\n## Functional requirements\n\n"
                + _fenced(blocks["functional-requirements"])
                + "\n## Non-functional requirements\n\n" + _fenced(blocks["non-functional-requirements"]))
    if file == "design.md":
        return (head + f"# {feature} — design\n\n"
                "## Public surface\n\nThe structs, each field with its invariants; then the interfaces over them.\n\n"
                "## Invariants\n\nThe properties that must always hold.\n\n"
                "## Metrics\n\nThe signals that tell whether the feature works, or N/A with a one-line reason.\n\n"
                "## Architecture\n\n" + _fenced(blocks["architecture"])
                + "\n## Class model\n\n" + _fenced(blocks["class-model"]))
    return head + f"# {feature} — tasks\n\n## Wave 1\n\n- **T1** The first task, its test first. *Gate: the check that proves it.*\n"


def write_specs(bundle: SpecBundle, spec_dir: Path | str) -> list[Path]:
    """Rewrite each block between its markers and nothing else; create a missing file from a
    skeleton. All or nothing: a file without a block's markers raises before any write.
    Returns the files that changed."""
    spec_dir = Path(spec_dir)
    planned: dict[Path, str] = {}
    for file in FILES:
        path = spec_dir / file
        blocks = {b.name: b for b in bundle.blocks if b.file == file}
        if not path.exists():
            planned[path] = _skeleton(bundle.feature, file, blocks)
            continue
        text = path.read_text(encoding="utf-8")
        for b in blocks.values():
            span = _span(text, b.name)
            if span is None:
                raise GenerateError(f"{file} has no {b.name} block: put {_open(b.name)} and "
                                    f"{_close(b.name)} where it belongs, then generate again")
            text = text[:span[0]] + b.body + text[span[1]:]
        planned[path] = text
    changed = []
    for path, text in planned.items():
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            path.write_text(text, encoding="utf-8")
            changed.append(path)
    return changed


def drift(bundle: SpecBundle, spec_dir: Path | str) -> list[GeneratedBlock]:
    """The blocks whose text on disk differs from the model's (missing counts)."""
    spec_dir = Path(spec_dir)
    texts = {f: (spec_dir / f).read_text(encoding="utf-8") if (spec_dir / f).is_file() else None for f in FILES}
    if not any(t and _ANY_MARKER.search(t) for t in texts.values()):
        return []  # never generated
    out = []
    for b in bundle.blocks:
        text = texts.get(b.file)
        span = _span(text, b.name) if text else None
        if span is None or text[span[0]:span[1]] != b.body:
            out.append(b)
    return out


# ── vocabulary (NFR-5) ───────────────────────────────────────────────────────────────


def vocabulary_flags(model: DesignModel, terms: set[str]) -> list[VocabularyFlag]:
    """Each backticked, word-like term in the feature's statements and summaries that is
    neither a glossary term nor a name the model defines. Advisory."""
    fs = focus_set(model)
    own = (lambda eid: fs.get(eid) == "new") if model.system is not None else (lambda eid: True)
    known = {t.lower() for t in terms}
    known |= {c.name.lower() for c in model.components} | {e.name.lower() for e in model.entities}
    known |= {f.name.lower() for e in model.entities for f in e.fields}
    texts = [(f"requirement:{r.id}", r.statement) for r in model.requirements]
    texts += [(f"story:{s.id}", s.summary) for s in model.stories if s.summary]
    texts += [(f"component:{c.name}", c.summary) for c in model.components if own(f"component:{c.name}")]
    texts += [(f"entity:{e.name}", e.summary) for e in model.entities if own(f"entity:{e.name}")]
    flags, seen = [], set()
    for where, text in texts:
        for token in _BACKTICK.findall(text or ""):
            term = token.strip()
            if term.lower() in seen or term.lower() in known or not _WORD_TERM.match(term):
                continue
            seen.add(term.lower())
            flags.append(VocabularyFlag(term, where))
    return flags


def generate_report(repo_root: Path | str, feature: str) -> int:
    """`foundry studio <feature> --generate`: rewrite the generated blocks, then print the
    files that changed, any vocabulary flags, and any banned filler in the generated text.
    Exit 1 on banned filler; 2 when the model does not load or a file lacks a block's markers."""
    from foundry.gate.prose import _lint_text
    from foundry.studio.load import load_model
    from foundry.studio.names import glossary_terms

    repo_root = Path(repo_root)
    path = repo_root / "roadmap" / "specs" / feature / "design-model.toml"
    try:
        model = load_model(path)
        changed = write_specs(generate_specs(model), path.parent)
    except (ModelError, GenerateError) as e:
        print(f"{feature}: {e}")
        return 2
    for p in changed:
        print(f"wrote {Path(os.path.relpath(p, repo_root)).as_posix()}")
    if not changed:
        print(f"{feature}: the spec is up to date")
    for f in vocabulary_flags(model, glossary_terms(repo_root)):
        print(f"flag: `{f.term}` in {f.where} is not in knowledge/glossary.md: define it there or use the canonical term")
    banned = [(where, block, phrase) for where, block, text in _generated_prose(model)
              for _, phrase in _lint_text([" ".join(text.split())])]
    for where, block, phrase in banned:  # AC-4.2: the gate's linter, on the text before it is wrapped
        print(f"prose: requirements.md ({block} block, {where}): '{phrase}' is banned filler; reword it in design-model.toml")
    return 1 if banned else 0


def _generated_prose(model: DesignModel) -> list[tuple[str, str, str]]:
    """(element id, block, text) for every model text the requirement blocks carry, unwrapped."""
    out = []
    for s in model.stories:
        out += [(f"story:{s.id}", "functional-requirements", x) for x in (s.title, s.summary) if x]
    for r in model.requirements:
        block = "functional-requirements" if r.kind == "functional" else "non-functional-requirements"
        out += [(f"requirement:{r.id}", block, x) for x in (r.title, r.statement) if x]
    return out
