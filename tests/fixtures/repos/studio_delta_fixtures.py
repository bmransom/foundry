"""A small system model and a feature delta on it (spec-studio US-6, US-7)."""

from __future__ import annotations

from pathlib import Path

SYSTEM = '''\
feature = "architecture"
title = "System"
summary = "the current system"

[[component]]
name = "user"
kind = "external"
summary = "a person"
[[component.interaction]]
to = "cli"
label = "runs"

[[component]]
name = "cli"
kind = "module"
summary = "entry point"
[[component.interaction]]
to = "core"
label = "calls"

[[component]]
name = "core"
kind = "module"
summary = "the core"
[[component.interaction]]
to = "store"
label = "writes"

[[component]]
name = "store"
kind = "store"
summary = "the data"

[[component]]
name = "other"
kind = "module"
summary = "unrelated to the feature"
[[component.interaction]]
to = "store"
label = "reads"

[[entity]]
name = "Record"
summary = "a stored record"
fields = [{ name = "id", type = "str" }]

[[decision]]
id = "storage"
title = "Store records as JSON lines"
status = "accepted"
affects = ["component:store"]
'''

DELTA = '''\
base = "../../../knowledge/architecture/design-model.toml"
feature = "demo"
title = "Demo"
summary = "adds a reporter"

[[story]]
id = "US-1"
title = "Report"

[[requirement]]
id = "AC-1.1"
kind = "functional"
story = "US-1"
statement = "WHEN asked, THE tool SHALL report."
touches = ["component:reporter", "component:core"]

[[requirement]]
id = "AC-1.2"
kind = "functional"
story = "US-1"
statement = "THE tool SHALL keep reports small."

[[component]]
name = "reporter"
kind = "module"
summary = "the new reporter"
[[component.interaction]]
to = "store"
label = "reads"

[[touch]]
id = "component:core"
change = "modify"
note = "calls the reporter"

[[decision]]
id = "report-format"
title = "Report as JSON"
status = "open"
affects = ["component:reporter", "component:core"]
'''


def write_delta(root: Path, delta: str = DELTA, system: str = SYSTEM) -> Path:
    sysdir = root / "knowledge" / "architecture"
    sysdir.mkdir(parents=True, exist_ok=True)
    (sysdir / "design-model.toml").write_text(system, encoding="utf-8")
    path = root / "roadmap" / "specs" / "demo" / "design-model.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(delta, encoding="utf-8")
    return path
