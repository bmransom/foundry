"""spec-studio US-7: the punch list — what is left, derived, in the studio and the terminal."""

from __future__ import annotations

import json

from foundry.cli import main
from foundry.studio.load import load_model
from foundry.studio.punch import punch_list, scenario_tags
from foundry.studio.review import post_comment, resolve_comment
from studio_delta_fixtures import DELTA, write_delta

FEATURE = '''\
Feature: demo
  @AC-1.2 @smoke
  Scenario: Reports stay small
    Given a report
'''


def _punch(tmp_path):
    path = write_delta(tmp_path)
    return path, punch_list(load_model(path), path, tmp_path)


def test_scenario_tags_map_criteria_to_their_scenario(tmp_path):
    (tmp_path / "features").mkdir()
    (tmp_path / "features" / "demo.feature").write_text(FEATURE)
    assert scenario_tags(tmp_path / "features", tmp_path) == {"AC-1.2": "features/demo.feature:3"}


def test_the_list_orders_decisions_then_comments_then_unchecked_criteria(tmp_path):
    path = write_delta(tmp_path)
    post_comment(path.parent, load_model(path), "component:reporter", "name it summarize?")
    items = punch_list(load_model(path), path, tmp_path)
    assert [(i.kind, i.target) for i in items] == [
        ("decide", "decision:report-format"),
        ("resolve", "component:reporter"),
        ("check", "requirement:AC-1.1"),  # traced to the changes, so it comes first
        ("check", "requirement:AC-1.2"),
    ]
    decide = items[0]
    fmt_line = DELTA.splitlines().index('id = "report-format"') + 1
    assert decide.location == f"roadmap/specs/demo/design-model.toml:{fmt_line}"
    assert items[1].location.startswith("roadmap/specs/demo/design-comments.json:")
    assert items[2].reason.startswith("no Scenario checks AC-1.1")


def test_items_disappear_as_they_are_done(tmp_path):
    path = write_delta(tmp_path)
    c = post_comment(path.parent, load_model(path), "component:core", "ok?")
    resolve_comment(path.parent, c.id)
    path.write_text(DELTA.replace('status = "open"', 'status = "accepted"'))
    (tmp_path / "features").mkdir()
    (tmp_path / "features" / "demo.feature").write_text(FEATURE.replace("@AC-1.2", "@AC-1.1 @AC-1.2"))
    assert punch_list(load_model(path), path, tmp_path) == []


def test_only_the_features_own_decisions_need_deciding(tmp_path):
    system_open = DELTA  # the base's decision is accepted; make sure base decisions never appear
    path = write_delta(tmp_path, system_open)
    assert all(i.target != "decision:storage" for i in punch_list(load_model(path), path, tmp_path))


def test_check_prints_the_list_and_exits_nonzero_until_ready(tmp_path, monkeypatch, capsys):
    path = write_delta(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert main(["studio", "demo", "--check"]) == 1
    out = capsys.readouterr().out
    assert "demo: 3 left" in out and "Decisions (1)" in out and "Unchecked criteria (2)" in out
    assert "roadmap/specs/demo/design-model.toml:" in out
    assert main(["studio", "demo", "--check", "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert [i["kind"] for i in data["items"]] == ["decide", "check", "check"]
    path.write_text(DELTA.replace('status = "open"', 'status = "accepted"'))
    (tmp_path / "features").mkdir()
    (tmp_path / "features" / "demo.feature").write_text(FEATURE.replace("@AC-1.2", "@AC-1.1 @AC-1.2"))
    assert main(["studio", "demo", "--check"]) == 0
    assert "demo: ready" in capsys.readouterr().out


def test_an_unchecked_criterion_points_at_its_requirements_md_line(tmp_path):
    """T3e: the location is the criterion's line in requirements.md when it is there."""
    from studio_delta_fixtures import write_delta
    path = write_delta(tmp_path)
    (path.parent / "requirements.md").write_text("# demo\n\n- AC-1.1 WHEN asked, THE tool SHALL report.\n", encoding="utf-8")
    items = {i.target: i.location for i in punch_list(load_model(path), path, tmp_path) if i.kind == "check"}
    assert items["requirement:AC-1.1"] == "roadmap/specs/demo/requirements.md:3"
    assert items["requirement:AC-1.2"].startswith("roadmap/specs/demo/design-model.toml:"), "falls back to the model"


def test_check_reports_a_malformed_comments_file(tmp_path, monkeypatch, capsys):
    from studio_fixtures import write_model
    path = write_model(tmp_path)
    (path.parent / "design-comments.json").write_text("{not json", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    assert main(["studio", "demo", "--check"]) == 2
    assert "malformed comments file" in capsys.readouterr().out
