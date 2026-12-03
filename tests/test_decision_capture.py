"""decision-ui Wave 2: capture, vocabulary check, persist ADR."""

from __future__ import annotations

import pytest

from foundry.decision import capture as cap
from foundry.decision.model import DecisionError, DecisionOutcome, Option, OpenDecision, Consequence

NOW = "2026-12-02T12:00:00Z"


def _decision():
    return OpenDecision(
        id="demo", title="Demo decision", context="why",
        options=(
            Option("A", "first", (Consequence("simple", "benefit"),)),
            Option("B", "second", (Consequence("scales", "benefit"), Consequence("costly", "cost"))),
        ),
        card_ref="decision-ui",
    )


def test_capture_requires_a_real_option():
    with pytest.raises(DecisionError):
        cap.capture(_decision(), "Z", "because", NOW)


def test_capture_requires_nonempty_rationale():
    with pytest.raises(DecisionError):
        cap.capture(_decision(), "A", "   ", NOW)


def test_capture_builds_outcome():
    o = cap.capture(_decision(), "B", "it scales for our load", NOW)
    assert o.decision_id == "demo" and o.chosen_option == "B"
    assert o.rationale == "it scales for our load" and o.decided_at == NOW


def test_vocabulary_flags_unregistered_backticked_term(tmp_path):
    (tmp_path / "knowledge").mkdir()
    (tmp_path / "knowledge" / "glossary.md").write_text(
        "| **Rolling lookahead** | a policy | — | — |\n", encoding="utf-8")
    d = _decision()
    o = cap.capture(d, "A", "use the `Belief Layer`, not `Rolling lookahead`", NOW)
    flags = cap.check_vocabulary(o, d, tmp_path)
    terms = {f.term for f in flags}
    assert "Belief Layer" in terms          # absent from glossary → flagged
    assert "Rolling lookahead" not in terms  # present → not flagged


def test_persist_writes_decision_typed_adr_append_only(tmp_path):
    d = _decision()
    o = cap.capture(d, "B", "it scales", NOW)
    adr = cap.persist_adr(o, d, tmp_path)
    assert adr.path == "knowledge/decisions/demo.md"
    text = (tmp_path / adr.path).read_text(encoding="utf-8")
    assert "type: decision" in text
    assert "Chose **B**" in text and "it scales" in text
    assert "## Considered options" in text and "## Consequences" in text
    # append-only: a second persist refuses to overwrite
    with pytest.raises(DecisionError):
        cap.persist_adr(o, d, tmp_path)


def test_persisted_adr_frontmatter_passes_strict_yaml(tmp_path):
    # the blocking bug: a title/description containing ': ' must be quoted so the
    # knowledge check (strict YAML) accepts the landed ADR. Run foundry's own checker.
    import importlib.util
    from pathlib import Path as _P
    d = OpenDecision(
        id="store", title="Store: SQLite vs Postgres", context="which db",
        options=(Option("SQLite", "embedded", (Consequence("simple", "benefit"),)),
                 Option("Postgres", "server", (Consequence("ops", "cost"),))),
    )
    o = cap.capture(d, "SQLite", "zero ops wins", NOW)
    adr = cap.persist_adr(o, d, tmp_path)
    content = (tmp_path / adr.path).read_text(encoding="utf-8")
    assert 'title: "Store: SQLite vs Postgres"' in content  # quoted → safe

    kpy = _P(__file__).resolve().parents[1] / "scripts" / "knowledge.py"
    spec = importlib.util.spec_from_file_location("kpy", kpy)
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert mod.strict_yaml_errors(content) == []  # no unquoted ': ' rejection
