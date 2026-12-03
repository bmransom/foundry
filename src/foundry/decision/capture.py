"""Capture a decision, soft-check its vocabulary, persist it as an ADR (Wave 2).

`capture` validates and builds the outcome; `check_vocabulary` soft-flags backticked
domain terms absent from the glossary (advisory in the prototype); `persist_adr` writes a
`decision`-typed OKF record under `knowledge/decisions/`, append-only (supersede, never
overwrite). Stdlib only.
"""

from __future__ import annotations

import re
from pathlib import Path

from foundry.decision.model import (
    AdrRecord,
    DecisionError,
    DecisionOutcome,
    OpenDecision,
    VocabularyFlag,
)

_GLOSSARY_REL = "knowledge/glossary.md"
_ADR_DIR_REL = "knowledge/decisions"
_TERM_RE = re.compile(r"\|\s*\*\*(.+?)\*\*\s*\|")  # a `| **Term** |` glossary row
_BACKTICK_RE = re.compile(r"`([^`]+)`")
_WORD_TERM = re.compile(r"[A-Za-z][A-Za-z ]+$")  # a word-like phrase, not a code/path token


def _yaml_scalar(v: str) -> str:
    """A double-quoted YAML scalar — safe for values containing ': ', '#', etc."""
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def capture(decision: OpenDecision, chosen_option: str, rationale: str, now: str) -> DecisionOutcome:
    """Build a validated outcome; raise on an unresolved option or empty rationale."""
    if decision.option(chosen_option) is None:
        raise DecisionError(f"'{chosen_option}' is not an option of decision '{decision.id}'")
    if not rationale.strip():
        raise DecisionError("a decision needs a non-empty rationale")
    return DecisionOutcome(
        decision_id=decision.id,
        chosen_option=chosen_option,
        rationale=rationale.strip(),
        decided_at=now,
    )


def glossary_terms(repo_root: Path | str) -> set[str]:
    """The canonical terms (lowercased) from the glossary's `| **Term** |` rows."""
    path = Path(repo_root) / _GLOSSARY_REL
    if not path.is_file():
        return set()
    return {m.group(1).strip().lower() for m in _TERM_RE.finditer(path.read_text(encoding="utf-8"))}


def check_vocabulary(outcome: DecisionOutcome, decision: OpenDecision, repo_root: Path | str) -> list[VocabularyFlag]:
    """Soft-flag a backticked, word-like term in the rationale that the glossary lacks."""
    terms = glossary_terms(repo_root)
    flags: list[VocabularyFlag] = []
    seen: set[str] = set()
    for token in _BACKTICK_RE.findall(outcome.rationale):
        t = token.strip()
        key = t.lower()
        if key in seen or not _WORD_TERM.match(t):
            continue
        if key not in terms:
            seen.add(key)
            flags.append(VocabularyFlag(term=t, where=f"rationale of '{decision.id}'", suggestion="register"))
    return flags


def adr_path(repo_root: Path | str, decision_id: str) -> Path:
    return Path(repo_root) / _ADR_DIR_REL / f"{decision_id}.md"


def persist_adr(outcome: DecisionOutcome, decision: OpenDecision, repo_root: Path | str) -> AdrRecord:
    """Write the ADR as a `decision`-typed OKF record; append-only — refuse to overwrite."""
    chosen = decision.option(outcome.chosen_option)
    if chosen is None:  # defensive; capture already guaranteed it
        raise DecisionError(f"outcome names unknown option '{outcome.chosen_option}'")
    path = adr_path(repo_root, decision.id)
    if path.exists():
        raise DecisionError(
            f"an ADR for '{decision.id}' already exists at {path}; supersede it, do not overwrite"
        )
    path.parent.mkdir(parents=True, exist_ok=True)

    options_block = "\n".join(
        f"- **{o.name}** — {o.summary}"
        + "".join(f"\n  - {c.kind}: {c.text}" for c in o.consequences)
        for o in decision.options
    )
    consequences_block = (
        "\n".join(f"- {c.kind}: {c.text}" for c in chosen.consequences) or "- (none stated)"
    )
    frontmatter = {
        "title": decision.title,
        "type": "decision",
        "description": f"Decision: {decision.title} — chose {outcome.chosen_option}.",
        "lifecycle": "current",
    }
    # Free-text values may contain ': ' — strict YAML (the knowledge check / VitePress)
    # reads that as a nested mapping, so quote them. Bare words (type, lifecycle) are safe.
    _QUOTED = {"title", "description"}
    fm = (
        "---\n"
        + "\n".join(f"{k}: {_yaml_scalar(v)}" if k in _QUOTED else f"{k}: {v}"
                    for k, v in frontmatter.items())
        + "\n---\n"
    )
    card = f" · card: {decision.card_ref}" if decision.card_ref else ""
    body = (
        f"\n# {decision.title}\n\n"
        f"**Status:** accepted ({outcome.decided_at}){card}\n\n"
        f"## Context\n\n{decision.context}\n\n"
        f"## Considered options\n\n{options_block}\n\n"
        f"## Outcome\n\nChose **{outcome.chosen_option}**.\n\n{outcome.rationale}\n\n"
        f"## Consequences\n\n{consequences_block}\n"
    )
    path.write_text(fm + body, encoding="utf-8")
    return AdrRecord(path=str(path.relative_to(Path(repo_root))), frontmatter=frontmatter, body=body)
