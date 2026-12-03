"""decision-ui Wave 3: the playable loop — render + apply_choice end to end."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from foundry.decision import server
from foundry.decision.model import Option, OpenDecision, Consequence

NOW = "2026-12-02T12:00:00Z"


def test_render_surface_shows_cards_and_empty_state():
    assert "No open decisions" in server.render_surface([])
    d = OpenDecision("x", "Pick a store", "ctx",
                     (Option("SQLite", "embedded", (Consequence("simple", "benefit"),)),
                      Option("Postgres", "server", (Consequence("ops", "cost"),))))
    out = server.render_surface([d])
    assert "Pick a store" in out and "SQLite" in out and "Postgres" in out
    assert "benefit: simple" in out and 'name="chosen_option"' in out


def _mini_repo(tmp_path) -> Path:
    # a minimal foundry-ish repo: a knowledge base + one open decision
    (tmp_path / "knowledge").mkdir()
    (tmp_path / "knowledge" / "glossary.md").write_text(
        "# Glossary\n\n| Term | Definition |\n|---|---|\n| **Postgres** | the db |\n", encoding="utf-8")
    (tmp_path / "roadmap" / "decisions").mkdir(parents=True)
    (tmp_path / "roadmap" / "decisions" / "store.md").write_text(
        "---\nid: store\ntitle: Pick a store\nstatus: open\n---\n\n"
        "## Context\nWhich datastore.\n\n## Options\n\n"
        "### SQLite\nembedded.\n- benefit: zero ops\n\n"
        "### Postgres\nserver.\n- cost: ops burden\n", encoding="utf-8")
    return tmp_path


def test_apply_choice_lands_an_adr_and_round_trips(tmp_path):
    repo = _mini_repo(tmp_path)
    adr, flags = server.apply_choice(repo, "store", "SQLite", "zero ops wins for a solo tool", now=NOW)
    assert adr.path == "knowledge/decisions/store.md"
    text = (repo / adr.path).read_text(encoding="utf-8")
    assert "type: decision" in text and "Chose **SQLite**" in text
    assert "zero ops wins" in text


def test_apply_choice_flags_unregistered_vocab(tmp_path):
    repo = _mini_repo(tmp_path)
    _, flags = server.apply_choice(repo, "store", "Postgres", "use `Write Ahead Log` tuning", now=NOW)
    assert any(f.term == "Write Ahead Log" for f in flags)  # not in glossary → flagged


def test_apply_choice_rejects_bad_option(tmp_path):
    repo = _mini_repo(tmp_path)
    with pytest.raises(server.cap.DecisionError):
        server.apply_choice(repo, "store", "Mongo", "nope", now=NOW)
