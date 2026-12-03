"""Load open decisions from `roadmap/decisions/*.md` (the derived read source).

One markdown file per decision: a `---` frontmatter block (id, title, status, card_ref)
then `## Context`, `## Drivers` (a bullet list), and `## Options` (a `###` per option, each
with a one-line summary and `- <kind>: <text>` consequence bullets). Read-only — this module
never writes. Stdlib only.
"""

from __future__ import annotations

import re
from pathlib import Path

from foundry.decision.model import Consequence, DecisionError, OpenDecision, Option

_DECISIONS_REL = "roadmap/decisions"
_CONSEQUENCE_RE = re.compile(r"^-\s*(benefit|cost|risk)\s*:\s*(.+)$", re.IGNORECASE)


def decisions_dir(repo_root: Path | str) -> Path:
    return Path(repo_root) / _DECISIONS_REL


def _frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        raise DecisionError("frontmatter opened with '---' but was never closed")
    _, fm, body = parts
    data: dict = {}
    for line in fm.strip().splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            data[k.strip()] = v.strip()
    return data, body.lstrip("\n")


def _sections(body: str) -> dict[str, str]:
    """Split a body into its `## Heading` sections, keyed by lowercased heading."""
    out: dict[str, str] = {}
    current = None
    buf: list[str] = []
    for line in body.splitlines():
        if line.startswith("## "):
            if current is not None:
                out[current] = "\n".join(buf).strip()
            current = line[3:].strip().lower()
            buf = []
        elif current is not None:
            buf.append(line)
    if current is not None:
        out[current] = "\n".join(buf).strip()
    return out


def _parse_options(options_section: str) -> list[Option]:
    """Each `### name` starts an option; following lines are its summary + consequences."""
    options: list[Option] = []
    name = None
    summary_lines: list[str] = []
    consequences: list[Consequence] = []

    def flush():
        if name is not None:
            options.append(
                Option(name=name, summary=" ".join(summary_lines).strip(),
                       consequences=tuple(consequences))
            )

    for line in options_section.splitlines():
        if line.startswith("### "):
            flush()
            name = line[4:].strip()
            summary_lines, consequences = [], []
            continue
        if name is None:
            continue
        m = _CONSEQUENCE_RE.match(line.strip())
        if m:
            consequences.append(Consequence(text=m.group(2).strip(), kind=m.group(1).lower()))
        elif line.strip():
            summary_lines.append(line.strip())
    flush()
    return options


def parse_decision(text: str, *, fallback_id: str) -> OpenDecision:
    fm, body = _frontmatter(text)
    sections = _sections(body)
    if "options" not in sections:
        raise DecisionError(f"decision '{fm.get('id', fallback_id)}' has no ## Options section")
    drivers = tuple(
        line.lstrip("- ").strip()
        for line in sections.get("drivers", "").splitlines()
        if line.strip().startswith("-")
    )
    return OpenDecision(
        id=fm.get("id", fallback_id),
        title=fm.get("title", fallback_id),
        context=sections.get("context", ""),
        options=tuple(_parse_options(sections["options"])),  # OpenDecision enforces >=2
        drivers=drivers,
        card_ref=fm.get("card_ref") or None,
        status=fm.get("status", "open"),
    )


def load_open_decisions(repo_root: Path | str) -> list[OpenDecision]:
    """Every open decision under roadmap/decisions/ (README.md and non-open skipped)."""
    out: list[OpenDecision] = []
    for path in sorted(decisions_dir(repo_root).glob("*.md")):
        if path.name == "README.md":
            continue
        decision = parse_decision(path.read_text(encoding="utf-8"), fallback_id=path.stem)
        if decision.status == "open":
            out.append(decision)
    return out
