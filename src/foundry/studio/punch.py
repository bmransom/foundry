"""The punch list (design.md §Interfaces `punch_list`; spec-studio US-7): what is left
before a feature is ready, derived on every read, never authored.

In order: the feature's open decisions (they unblock the design), its open comments, then
the names a reader must decode (names.py), the generated spec blocks the model no longer
matches (generate.py), then the acceptance criteria no Scenario checks
— traced criteria first, in the build order of the elements they touch. A criterion is checked when a `features/*.feature` Scenario
carries its id as a tag (`@AC-7.1`). Every item carries the `path:line` of its source, so
an editor or a terminal can jump to it; `foundry studio <feature> --check` prints the list.
"""

from __future__ import annotations

import json
import math
import os
import re
from dataclasses import asdict, dataclass
from pathlib import Path

from foundry.studio.focus import focus_set, node_of
from foundry.studio.generate import drift, generate_specs, marker_line
from foundry.studio.graph import build_order, to_graph
from foundry.studio.load import element_ids, load_model
from foundry.studio.locate import definitions
from foundry.studio.names import glossary_words, obscure_words, reason
from foundry.studio.model import DesignModel, ModelError
from foundry.studio.review import CommentError, comments_path, load_comments, orphaned_ids

_TAG = re.compile(r"@(AC-\d+\.\d+)\b")
GROUPS = (("decide", "Decisions"), ("resolve", "Comments"), ("rename", "Names"), ("regenerate", "Out of date"),
          ("check", "Unchecked criteria"))


@dataclass(frozen=True)
class PunchItem:
    kind: str  # decide | resolve | rename | regenerate | check
    target: str  # the element id to act on, or view:requirements for a regenerate item
    reason: str  # one line
    location: str | None = None  # path:line of its source, relative to the repo root


def _rel(path: Path, repo_root: Path) -> str:
    return Path(os.path.relpath(path, repo_root)).as_posix()


def scenario_tags(features_dir: Path, repo_root: Path) -> dict[str, str]:
    """Acceptance-criterion id -> `path:line` of the first Scenario tagged with it."""
    out: dict[str, str] = {}
    if not features_dir.is_dir():
        return out
    for path in sorted(features_dir.rglob("*.feature")):
        pending: list[str] = []
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            s = line.strip()
            if s.startswith("@"):
                pending += _TAG.findall(s)
            elif s.startswith(("Scenario:", "Scenario Outline:", "Example:")):
                for ac in pending:
                    out.setdefault(ac, f"{_rel(path, repo_root)}:{n}")
                pending = []
            elif s and not s.startswith("#"):
                pending = []
    return out


def _table_line(path: Path, table: str, key_line: str) -> int | None:
    """The line of `key_line` inside a `[[table]]`, 1-based."""
    current = None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for n, line in enumerate(lines, 1):
        s = line.strip()
        if s.startswith("[["):
            current = s
        elif current == f"[[{table}]]" and s == key_line:
            return n
    return None


def _line_matching(path: Path, pattern: str) -> int | None:
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    rx = re.compile(pattern)
    return next((n for n, line in enumerate(lines, 1) if rx.search(line)), None)


def _loc(path: Path, line: int | None, repo_root: Path) -> str | None:
    return f"{_rel(path, repo_root)}:{line}" if line else None


def punch_list(model: DesignModel, model_path: Path | str, repo_root: Path | str) -> list[PunchItem]:
    model_path, repo_root = Path(model_path), Path(repo_root)
    feature_dir = model_path.parent
    base_decisions = {d.id for d in model.system.decisions} if model.system else set()
    items: list[PunchItem] = []
    for d in model.decisions:
        if d.id not in base_decisions and d.status == "open":
            line = _table_line(model_path, "decision", f'id = "{d.id}"')
            items.append(PunchItem("decide", f"decision:{d.id}", d.question or d.title, _loc(model_path, line, repo_root)))
    comments = load_comments(feature_dir)
    orphaned = orphaned_ids(comments, model)
    cpath = comments_path(feature_dir)
    for c in comments:
        if c.status == "open":
            first = c.body.splitlines()[0] if c.body else ""
            reason = ("orphaned: " if c.id in orphaned else "") + (first[:77] + "…" if len(first) > 78 else first)
            line = _line_matching(cpath, rf'"id": "{re.escape(c.id)}"')
            items.append(PunchItem("resolve", str(c.target), reason, _loc(cpath, line, repo_root)))
    items += _rename_items(model, model_path, repo_root)
    items += _regenerate_items(model, model_path, repo_root)
    tags = scenario_tags(repo_root / "features", repo_root)
    wave: dict[str, int] = {}
    for kind in ("architecture", "data-model"):
        for i, nodes in enumerate(build_order(to_graph(model, kind))):
            for n in nodes:
                wave[n] = i
    unchecked = [r for r in model.requirements if r.kind == "functional" and r.id not in tags]
    unchecked.sort(key=lambda r: min((wave.get(node_of(t), math.inf) for t in r.touches), default=math.inf))
    req_md = feature_dir / "requirements.md"
    for r in unchecked:
        line = _line_matching(req_md, rf"^- {re.escape(r.id)}\b")
        where = _loc(req_md, line, repo_root) if line else _loc(
            model_path, _table_line(model_path, "requirement", f'id = "{r.id}"'), repo_root)
        items.append(PunchItem("check", f"requirement:{r.id}", f"no Scenario checks {r.id}: {r.statement}", where))
    return items


def _name_of(element_id: str) -> str | None:
    """The authored name inside an element id, or None for ids that are not names."""
    kind, _, ref = element_id.partition(":")
    if kind in ("component", "entity", "decision"):
        return ref
    if kind in ("field", "relationship"):
        return ref.split(".", 1)[1]
    return None


def _rename_items(model: DesignModel, model_path: Path, repo_root: Path) -> list[PunchItem]:
    """AC-7.7: each obscure word in a name the feature defines (all names, without a base)."""
    fs = focus_set(model)
    own = [e for e, c in fs.items() if c == "new"] if model.system is not None else element_ids(model)
    allowed, defs, out = glossary_words(repo_root), definitions(model, model_path, repo_root), []
    for eid in own:
        name = _name_of(eid)
        for word, spelling in obscure_words(name, allowed) if name else ():
            out.append(PunchItem("rename", eid, reason(word, spelling), defs.get(eid)))
    return out


def _regenerate_items(model: DesignModel, model_path: Path, repo_root: Path) -> list[PunchItem]:
    """AC-4.4: each generated block whose text no longer matches the model."""
    out = []
    for b in drift(generate_specs(model), model_path.parent):
        path = model_path.parent / b.file
        line = marker_line(path, b.name)
        if line:
            reason, where = f"{b.file}: the {b.name} block no longer matches the model; run foundry studio {model.feature} --generate", _loc(path, line, repo_root)
        else:
            reason, where = f"{b.file}: the {b.name} block is missing; add its markers, then run foundry studio {model.feature} --generate", (_rel(path, repo_root) if path.exists() else None)
        out.append(PunchItem("regenerate", "view:requirements", reason, where))
    return out


def evidence(model: DesignModel, repo_root: Path | str) -> dict[str, str]:
    """Requirement id -> the `path:line` of the Scenario that checks it."""
    tags = scenario_tags(Path(repo_root) / "features", Path(repo_root))
    return {r.id: tags[r.id] for r in model.requirements if r.id in tags}


def check_report(repo_root: Path | str, feature: str, as_json: bool = False) -> int:
    """`foundry studio <feature> --check`: print the punch list; exit 1 while it is not
    empty, 2 when the model does not load."""
    repo_root = Path(repo_root)
    model_path = repo_root / "roadmap" / "specs" / feature / "design-model.toml"
    try:
        items = punch_list(load_model(model_path), model_path, repo_root)
    except ModelError as e:
        print(f"{feature}: the design model does not load\n{e}")
        return 2
    except CommentError as e:
        print(f"{feature}: {e}")
        return 2
    if as_json:
        print(json.dumps({"feature": feature, "ready": not items, "items": [asdict(i) for i in items]}, indent=2))
        return 1 if items else 0
    if not items:
        print(f"{feature}: ready")
        return 0
    print(f"{feature}: {len(items)} left")
    width = max(len(i.location or "") for i in items)
    for kind, title in GROUPS:
        group = [i for i in items if i.kind == kind]
        if group:
            print(f"{title} ({len(group)})")
            for i in group:
                print(f"  {(i.location or '').ljust(width)}  {i.kind:<7}  {i.target}  {i.reason}")
    return 1
