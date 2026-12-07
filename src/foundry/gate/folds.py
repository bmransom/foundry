"""The Done-card check (spec-studio AC-10.11, design.md §Folding): a Done roadmap card whose
Spec names a feature delta must have that feature in the fold log, since its merging PR's last
commit folds it (`foundry studio <feature> --fold`).
"""

from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path

_SPEC_DIR = re.compile(r"roadmap/specs/([^/\s`|]+)")


def _done(status: str) -> bool:
    return status.startswith(("Done", "**Done**"))


def check(repo_root: Path | str) -> tuple[bool, list[str]]:
    from foundry.board import board_path, parse_board
    from foundry.studio.fold import fold_log, log_path
    from foundry.studio.model import ModelError

    repo_root = Path(repo_root)
    board = board_path(repo_root)
    if not board.is_file():
        return True, []
    rel = lambda p: Path(os.path.relpath(p, repo_root)).as_posix()
    findings: list[str] = []
    for card in parse_board(board.read_text(encoding="utf-8")):
        if not _done(card.status):
            continue
        for name in dict.fromkeys(_SPEC_DIR.findall(card.spec)):
            model = repo_root / "roadmap" / "specs" / name / "design-model.toml"
            try:
                base = tomllib.loads(model.read_text(encoding="utf-8")).get("base")
            except (OSError, tomllib.TOMLDecodeError):
                continue  # no design model here, or the generated check reports it
            if not isinstance(base, str) or not base:
                continue
            snapshot = Path(os.path.normpath(model.parent / base))
            try:
                folded = {f.feature for f in fold_log(snapshot)}
            except ModelError as e:
                findings.append(f"folds: {e}")
                continue
            if name not in folded:
                findings.append(f"folds: roadmap card '{card.id}' is Done, but '{name}' is missing from the fold log "
                                f"{rel(log_path(snapshot))}; run foundry studio {name} --fold as its merging PR's "
                                "last commit")
    findings = list(dict.fromkeys(findings))
    return not findings, findings
