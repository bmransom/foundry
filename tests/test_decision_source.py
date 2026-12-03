"""decision-ui Wave 1: the structs + loader (roadmap/decisions/*.md → OpenDecision)."""

from __future__ import annotations

import pytest

from foundry.decision.model import DecisionError
from foundry.decision import source

_SAMPLE = """---
id: sample
title: A sample decision
status: open
card_ref: decision-ui
---

## Context
Why we must choose.

## Drivers
- speed
- safety

## Options

### Option A
The first way.
- benefit: it is simple
- risk: it is limited

### Option B
The second way.
- benefit: it scales
- cost: more to build
"""


def _write(tmp_path, name, text):
    d = tmp_path / "roadmap" / "decisions"
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_text(text, encoding="utf-8")


def test_parse_decision_shape():
    d = source.parse_decision(_SAMPLE, fallback_id="x")
    assert d.id == "sample" and d.title == "A sample decision"
    assert d.card_ref == "decision-ui" and d.status == "open"
    assert d.drivers == ("speed", "safety")
    assert [o.name for o in d.options] == ["Option A", "Option B"]
    a = d.option("Option A")
    assert a.summary == "The first way."
    assert [(c.kind, c.text) for c in a.consequences] == [("benefit", "it is simple"), ("risk", "it is limited")]


def test_one_option_is_a_load_error():
    text = _SAMPLE.split("### Option B")[0]  # drop the second option
    with pytest.raises(DecisionError):
        source.parse_decision(text, fallback_id="x")


def test_load_open_decisions_skips_readme_and_non_open(tmp_path):
    _write(tmp_path, "README.md", "# not a decision")
    _write(tmp_path, "a.md", _SAMPLE)
    _write(tmp_path, "done.md", _SAMPLE.replace("status: open", "status: superseded"))
    loaded = source.load_open_decisions(tmp_path)
    assert [d.id for d in loaded] == ["sample"]  # README + superseded skipped


def test_real_repo_decisions_parse():
    # the dog-food decisions under this repo's roadmap/decisions/ load cleanly
    from pathlib import Path
    repo = Path(__file__).resolve().parents[1]
    loaded = source.load_open_decisions(repo)
    ids = {d.id for d in loaded}
    assert {"two-way-sync", "vocab-linter"} <= ids
    for d in loaded:
        assert len(d.options) >= 2
