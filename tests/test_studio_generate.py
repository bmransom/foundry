"""spec-studio US-4: compile the design model to the spec blocks it owns, regenerate them in
place, and report drift (AC-4.1–4.4, NFR-5)."""

from __future__ import annotations

import re

import pytest

from foundry.cli import main
from foundry.gate import generated as generated_gate
from foundry.gate.prose import _lint_text
from foundry.studio.generate import (
    GenerateError, drift, generate_specs, vocabulary_flags, write_specs,
)
from foundry.studio.load import load_model
from foundry.studio.punch import punch_list
from studio_delta_fixtures import DELTA, write_delta
from studio_fixtures import MINIMAL, copy_sample, write_model

STORIED = MINIMAL.replace('title = "Do the thing"\n', 'title = "Do the thing"\nsummary = "Why the thing matters."\n').replace(
    'category = "performance"\n', 'category = "performance"\ntitle = "Fast"\n')


def _body(bundle, name):
    return next(b.body for b in bundle.blocks if b.name == name)


def _outside_blocks(text):
    return re.sub(r"<!-- generated:([a-z-]+).*?<!-- /generated:\1 -->", "", text, flags=re.S)


def test_the_requirements_blocks_follow_the_model(tmp_path):
    bundle = generate_specs(load_model(write_model(tmp_path, STORIED)))
    assert bundle.feature == "demo"
    assert [(b.file, b.name) for b in bundle.blocks] == [
        ("requirements.md", "functional-requirements"), ("requirements.md", "non-functional-requirements"),
        ("design.md", "architecture"), ("design.md", "class-model")]
    assert _body(bundle, "functional-requirements") == (
        "### US-1 Do the thing\nWhy the thing matters.\n- AC-1.1 WHEN x happens, THE tool SHALL do y.\n")
    assert _body(bundle, "non-functional-requirements") == "- NFR-1 **Fast** (performance) — fast\n"


def test_a_long_criterion_wraps_at_90_columns(tmp_path):
    long = "WHEN " + "the engineer does a fairly long thing " * 5 + "THE tool SHALL respond."
    bundle = generate_specs(load_model(write_model(tmp_path, MINIMAL.replace("WHEN x happens, THE tool SHALL do y.", long))))
    lines = _body(bundle, "functional-requirements").splitlines()[1:]
    assert len(lines) > 1 and all(len(line) <= 90 for line in lines)
    assert lines[0].startswith("- AC-1.1 WHEN") and all(line.startswith("  ") for line in lines[1:])


def test_a_system_model_draws_every_component_and_entity(tmp_path):
    bundle = generate_specs(load_model(write_model(tmp_path)))
    arch = _body(bundle, "architecture")
    assert arch.startswith("```mermaid\nflowchart LR\n") and arch.rstrip().endswith("```")
    assert 'c_api("api")' in arch and 'c_db[("db")]' in arch, "a service is rounded, a store a cylinder"
    assert 'c_api -->|"reads"| c_db' in arch
    classes = _body(bundle, "class-model")
    assert "classDiagram" in classes and "class User" in classes and "class Team" in classes
    assert "User --> Team : team" in classes
    assert "email" not in classes, "fields live once, in the Public surface"


def test_a_feature_draws_its_own_elements_and_the_base_ones_it_touches_or_reaches(tmp_path):
    delta = DELTA + '''
[[entity]]
name = "Report"
summary = "a report"
[[entity.relationship]]
to = "Record"
kind = "has-many"
label = "rows"
'''
    bundle = generate_specs(load_model(write_delta(tmp_path, delta)))
    arch = _body(bundle, "architecture")
    for name in ("reporter", "core", "store"):
        assert f'c_{name}' in arch
    assert "c_other" not in arch and "c_user" not in arch, "untouched, unreached base components stay out"
    assert "class c_core modified" in arch and "class c_store base" in arch
    assert "Dashed:" in arch, "a feature's diagram carries its legend"
    classes = _body(bundle, "class-model")
    assert 'Report "1" *-- "*" Record : rows' in classes and "<<existing>> Record" in classes


def test_the_dog_food_class_model_names_every_own_entity_and_no_field(tmp_path):
    model = load_model(copy_sample(tmp_path))
    classes = _body(generate_specs(model), "class-model")
    own = [e.name for e in model.entities if e.name not in {x.name for x in model.system.entities}]
    assert own and all(f"class {n}\n" in classes for n in own)
    allowed = re.compile(r'^(```(mermaid)?|classDiagram|  class \w+|  <<\w+>> \w+|  \w+ ("[^"]+" )?(\*--|-->|\.\.>) ("[^"]+" )?\w+ : .+)$')
    assert all(allowed.match(line) for line in classes.rstrip("\n").split("\n")), "no class bodies, so no fields"


def test_the_generated_dog_food_text_passes_the_prose_linter(tmp_path):
    bundle = generate_specs(load_model(copy_sample(tmp_path)))
    assert not [hit for b in bundle.blocks for hit in _lint_text(b.body.split("\n"))]


def test_missing_files_are_created_from_a_skeleton(tmp_path):
    path = write_model(tmp_path, STORIED)
    changed = write_specs(generate_specs(load_model(path)), path.parent)
    assert sorted(p.name for p in changed) == ["design.md", "requirements.md", "tasks.md"]
    for name in ("requirements.md", "design.md", "tasks.md"):
        assert (path.parent / name).read_text(encoding="utf-8").startswith("> **Status:** ")
    design = (path.parent / "design.md").read_text(encoding="utf-8")
    assert all(h in design for h in ("## Public surface", "## Invariants", "## Metrics", "## Architecture", "## Class model"))
    assert "<!-- generated:class-model · edit design-model.toml, not this block -->" in design
    assert "<!-- generated" not in (path.parent / "tasks.md").read_text(encoding="utf-8"), "tasks stay hand-written"
    assert write_specs(generate_specs(load_model(path)), path.parent) == [], "a second run changes nothing"


def test_regenerating_keeps_every_hand_written_line(tmp_path):
    path = write_model(tmp_path, STORIED)
    write_specs(generate_specs(load_model(path)), path.parent)
    design = path.parent / "design.md"
    design.write_text(design.read_text(encoding="utf-8").replace(
        "## Invariants\n", "## Invariants\n\n- A hand-written invariant that must survive.\n"), encoding="utf-8")
    before = {n: (path.parent / n).read_text(encoding="utf-8") for n in ("requirements.md", "design.md", "tasks.md")}
    path.write_text(STORIED.replace("THE tool SHALL do y.", "THE tool SHALL do z."), encoding="utf-8")
    changed = write_specs(generate_specs(load_model(path)), path.parent)
    assert [p.name for p in changed] == ["requirements.md"]
    after = {n: (path.parent / n).read_text(encoding="utf-8") for n in before}
    assert "THE tool SHALL do z." in after["requirements.md"]
    assert all(_outside_blocks(after[n]) == _outside_blocks(before[n]) for n in before)
    assert "A hand-written invariant that must survive." in after["design.md"]


def test_a_file_without_a_blocks_markers_is_refused_and_nothing_is_written(tmp_path):
    path = write_model(tmp_path, STORIED)
    (path.parent / "requirements.md").write_text("# demo\n\nHand-written only.\n", encoding="utf-8")
    with pytest.raises(GenerateError, match=r"requirements\.md.*functional-requirements"):
        write_specs(generate_specs(load_model(path)), path.parent)
    assert not (path.parent / "design.md").exists(), "all or nothing"
    assert (path.parent / "requirements.md").read_text(encoding="utf-8") == "# demo\n\nHand-written only.\n"


def test_a_spec_never_generated_cannot_drift(tmp_path):
    path = write_model(tmp_path, STORIED)
    (path.parent / "requirements.md").write_text("# demo\n", encoding="utf-8")
    assert drift(generate_specs(load_model(path)), path.parent) == []


def test_drift_is_on_the_punch_list_and_fails_the_gate_until_regenerated(tmp_path):
    path = write_model(tmp_path, STORIED)
    write_specs(generate_specs(load_model(path)), path.parent)
    assert generated_gate.check(tmp_path)[0] is True
    assert not [i for i in punch_list(load_model(path), path, tmp_path) if i.kind == "regenerate"]

    path.write_text(STORIED.replace("THE tool SHALL do y.", "THE tool SHALL do z."), encoding="utf-8")  # the seeded defect
    items = [i for i in punch_list(load_model(path), path, tmp_path) if i.kind == "regenerate"]
    assert [(i.target, i.location) for i in items] == [("view:requirements", "roadmap/specs/demo/requirements.md:7")]
    assert "functional-requirements" in items[0].reason and "--generate" in items[0].reason
    ok, findings = generated_gate.check(tmp_path)
    assert ok is False and any("requirements.md" in f and "functional-requirements" in f for f in findings)

    write_specs(generate_specs(load_model(path)), path.parent)
    assert generated_gate.check(tmp_path)[0] is True


def test_the_gate_check_skips_a_repo_with_no_design_models(tmp_path):
    assert generated_gate.check(tmp_path) == (True, ["generated: skipped (no roadmap/specs/*/design-model.toml)"])


def test_vocabulary_flags_mark_a_coined_term_and_spare_paths_and_glossary_terms(tmp_path):
    text = MINIMAL.replace("WHEN x happens, THE tool SHALL do y.",
                           "WHEN a `widget sync` or a `punch list` runs, THE tool SHALL write `design-model.toml` with `--check`.")
    flags = vocabulary_flags(load_model(write_model(tmp_path, text)), {"punch list"})
    assert [(f.term, f.where) for f in flags] == [("widget sync", "requirement:AC-1.1")]


def test_the_generate_command_writes_and_reports(tmp_path, monkeypatch, capsys):
    write_model(tmp_path, STORIED)
    monkeypatch.chdir(tmp_path)
    assert main(["studio", "demo", "--generate"]) == 0
    out = capsys.readouterr().out
    assert "wrote roadmap/specs/demo/requirements.md" in out
    assert main(["studio", "demo", "--generate"]) == 0
    assert "demo: the spec is up to date" in capsys.readouterr().out


def test_a_dependency_is_a_dashed_arrow_in_the_class_model(tmp_path):
    text = MINIMAL.replace('[[entity]]\nname = "Team"', '[[entity.relationship]]\nto = "Team"\nkind = "depends-on"\nlabel = "audits"\n\n[[entity]]\nname = "Team"')
    assert "User ..> Team : audits" in _body(generate_specs(load_model(write_model(tmp_path, text))), "class-model")


def test_generation_is_the_same_in_every_process(tmp_path):
    """String hashing differs per process; the blocks must not (or the gate flaps)."""
    import os
    import subprocess
    import sys
    path = copy_sample(tmp_path)
    code = ("import sys; from foundry.studio.generate import generate_specs; from foundry.studio.load import load_model; "
            "print(''.join(b.body for b in generate_specs(load_model(sys.argv[1])).blocks))")
    outs = {subprocess.run([sys.executable, "-c", code, str(path)], env={**os.environ, "PYTHONHASHSEED": seed},
                           capture_output=True, text=True, check=True).stdout for seed in ("1", "2", "3", "4", "5", "6")}
    assert len(outs) == 1


def test_angle_brackets_in_a_label_survive_mermaid(tmp_path):
    """Mermaid reads <…> in a label as HTML and drops it; the generator escapes it."""
    text = MINIMAL.replace('label = "reads"', 'label = "foundry <command>"')
    arch = _body(generate_specs(load_model(write_model(tmp_path, text))), "architecture")
    assert '-->|"foundry #lt;command#gt;"|' in arch and "<command>" not in arch


def test_generate_reports_banned_filler_in_the_text_it_generated(tmp_path, monkeypatch, capsys):
    """AC-4.2: the tool lints what it writes, naming the block."""
    write_model(tmp_path, STORIED.replace("THE tool SHALL do y.", "THE tool SHALL, at the end of the day, do y."))
    monkeypatch.chdir(tmp_path)
    assert main(["studio", "demo", "--generate"]) == 1
    out = capsys.readouterr().out
    assert "requirements.md" in out and "functional-requirements" in out and "at the end of the day" in out


def test_the_generated_legend_wraps_at_90_columns(tmp_path):
    from studio_delta_fixtures import write_delta as _write_delta
    arch = _body(generate_specs(load_model(_write_delta(tmp_path))), "architecture")
    prose = arch.split("```")[-1].strip().split("\n")
    assert prose and all(len(line) <= 90 for line in prose)


def test_the_gate_tells_a_missing_block_from_a_stale_one(tmp_path):
    path = write_model(tmp_path, STORIED)
    write_specs(generate_specs(load_model(path)), path.parent)
    design = path.parent / "design.md"
    design.write_text(re.sub(r"<!-- generated:class-model.*?<!-- /generated:class-model -->\n", "", design.read_text(encoding="utf-8"), flags=re.S), encoding="utf-8")
    ok, findings = generated_gate.check(tmp_path)
    assert not ok and any("class-model block is missing" in f and "add its markers" in f for f in findings), findings


def test_generate_catches_banned_filler_its_own_wrapping_splits(tmp_path, monkeypatch, capsys):
    """AC-4.2: lint the text before it is wrapped, not the wrapped lines."""
    from foundry.studio.generate import _wrap
    for n in range(1, 120):
        statement = "WHEN " + "x " * n + "happens, THE tool SHALL, at the end of the day, respond."
        if all("at the end of the day" not in line for line in _wrap(f"- AC-1.1 {statement}", rest="  ").split("\n")):
            break
    else:
        raise AssertionError("no split found")
    write_model(tmp_path, STORIED.replace("WHEN x happens, THE tool SHALL do y.", statement))
    monkeypatch.chdir(tmp_path)
    assert main(["studio", "demo", "--generate"]) == 1
    assert "at the end of the day" in capsys.readouterr().out
