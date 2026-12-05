"""Shared fixtures for the spec-studio tests: a minimal valid model and the dog-food sample."""

from __future__ import annotations

import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SAMPLE = REPO / "roadmap" / "specs" / "spec-studio" / "design-model.toml"
SYSTEM = REPO / "knowledge" / "architecture" / "design-model.toml"

MINIMAL = '''\
feature = "demo"
title = "Demo"
summary = "a minimal model"

[[story]]
id = "US-1"
title = "Do the thing"

[[requirement]]
id = "AC-1.1"
kind = "functional"
story = "US-1"
statement = "WHEN x happens, THE tool SHALL do y."

[[requirement]]
id = "NFR-1"
kind = "non-functional"
category = "performance"
statement = "fast"

[[component]]
name = "api"
kind = "service"
summary = "the API"
[[component.interaction]]
to = "db"
label = "reads"

[[component]]
name = "db"
kind = "store"
summary = "the store"

[[entity]]
name = "User"
summary = "a user"
fields = [
  { name = "email", type = "str" },
  { name = "team", type = "str", optional = true },
]
[[entity.relationship]]
to = "Team"
kind = "references"
label = "team"

[[entity]]
name = "Team"
summary = "a team"

[[decision]]
id = "d1"
title = "Pick a store"
status = "open"
affects = ["component:api"]
'''


def write_model(root: Path, text: str = MINIMAL, feature: str = "demo") -> Path:
    path = root / "roadmap" / "specs" / feature / "design-model.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def copy_sample(root: Path) -> Path:
    """The dog-food model and the system model it is a delta on."""
    path = root / "roadmap" / "specs" / "spec-studio" / "design-model.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(SAMPLE, path)
    system = root / "knowledge" / "architecture" / "design-model.toml"
    system.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(SYSTEM, system)
    return path
