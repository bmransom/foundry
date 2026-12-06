"""Generated-block drift (spec-studio AC-4.4): every `roadmap/specs/*/design-model.toml`
whose spec files carry generated blocks must match them. A block the model no longer
yields is a finding; regenerate with `foundry studio <feature> --generate`.
"""

from __future__ import annotations

import os
from pathlib import Path


def check(repo_root: Path | str) -> tuple[bool, list[str]]:
    from foundry.studio.generate import drift, generate_specs, marker_line
    from foundry.studio.load import load_model
    from foundry.studio.model import ModelError

    repo_root = Path(repo_root)
    models = sorted((repo_root / "roadmap" / "specs").glob("*/design-model.toml"))
    if not models:
        return True, ["generated: skipped (no roadmap/specs/*/design-model.toml)"]
    rel = lambda p: Path(os.path.relpath(p, repo_root)).as_posix()
    findings: list[str] = []
    for path in models:
        try:
            model = load_model(path)
        except ModelError as e:
            findings.append(f"generated: {rel(path)}: the design model does not load: {str(e).splitlines()[0]}")
            continue
        for b in drift(generate_specs(model), path.parent):
            if marker_line(path.parent / b.file, b.name):
                findings.append(f"generated: {rel(path.parent / b.file)}: the {b.name} block no longer matches "
                                f"design-model.toml; run foundry studio {model.feature} --generate")
            else:
                findings.append(f"generated: {rel(path.parent / b.file)}: the {b.name} block is missing; add its "
                                f"markers, then run foundry studio {model.feature} --generate")
    return not findings, findings
