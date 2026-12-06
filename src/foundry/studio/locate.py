"""Go to definition (spec-studio US-8): element id -> the `path:line` that declares it.

A table-aware scan of each model file — the feature's, the folded models', and the
snapshot's — that follows the
same shape `schema.read` maps: a `[[component]]`'s `name`, its `[[component.interaction]]`
`to`, an `[[entity]]`'s `name` and its `fields` inline tables, `[[entity.relationship]]`
`label`, and the `id` of stories, requirements, and decisions. An interaction a touch adds
(`[[touch.interaction]]`) points at the touch.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from foundry.studio.model import DesignModel

_KV = re.compile(r'''^([A-Za-z_][\w-]*)\s*=\s*(?:"([^"]*)"|'([^']*)')''')  # basic or literal string
_INLINE_NAME = re.compile(r'''\{\s*name\s*=\s*(?:"([^"]+)"|'([^']+)')''')
_ID_TABLES = {"story": "story", "requirement": "requirement", "decision": "decision"}


def _scan(text: str) -> dict[str, int]:
    out: dict[str, int] = {}
    table = owner = touch = None
    in_fields = False
    for n, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith("#"):
            continue
        if s.startswith("[[") and s.endswith("]]"):
            table, in_fields = s[2:-2].strip(), False
            continue
        if table == "entity" and (s.startswith("fields") or in_fields):
            in_fields = not s.endswith("]")
            for name in (a or b for a, b in _INLINE_NAME.findall(s)):
                out.setdefault(f"field:{owner}.{name}", n)
            continue
        m = _KV.match(s)
        if not m:
            continue
        key, value = m.group(1), m.group(2) if m.group(2) is not None else m.group(3)
        if table in ("component", "entity") and key == "name":
            owner = value
            out.setdefault(f"{table}:{value}", n)
        elif table == "component.interaction" and key == "to":
            out.setdefault(f"interaction:{owner}->{value}", n)
        elif table == "entity.relationship" and key == "label":
            out.setdefault(f"relationship:{owner}.{value}", n)
        elif table in _ID_TABLES and key == "id":
            out.setdefault(f"{_ID_TABLES[table]}:{value}", n)
        elif table == "touch" and key == "id":
            touch = value.partition(":")[2]
        elif table == "touch.interaction" and key == "to" and touch:
            out.setdefault(f"interaction:{touch}->{value}", n)
    return out


def model_files(model: DesignModel, model_path: Path | str) -> list[Path]:
    """The files an element may be defined in, nearest first: the feature's own, then each
    folded model its system derives from (latest fold first), then the snapshot."""
    from foundry.studio.fold import fold_inputs
    snapshot, folded, _ = fold_inputs(model_path) if model.base else (None, [], None)
    return [Path(model_path), *reversed(folded), *([snapshot] if snapshot else [])]


def definitions(model: DesignModel, model_path: Path | str, repo_root: Path | str) -> dict[str, str]:
    """Every element id -> `path:line` (path relative to the repo root): the feature's own
    file wins, then the latest fold that defines it, then the snapshot."""
    out: dict[str, str] = {}
    for path in model_files(model, model_path):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        rel = Path(os.path.relpath(path, repo_root)).as_posix()
        for eid, line in _scan(text).items():
            out.setdefault(eid, f"{rel}:{line}")
    return out
