"""spec-studio US-10: a merged feature is folded into the system model through the fold log
(design.md §Folding)."""

from __future__ import annotations

import time
from datetime import date
from pathlib import Path

import pytest

from foundry.studio import fold as fold_mod
from foundry.studio.focus import focus_set
from foundry.studio.fold import checksum, fold, fold_log, fold_step, structure, system_model, write_fold_log
from foundry.studio.generate import generate_specs
from foundry.studio.load import load_model, overlay, parse_model
from foundry.studio.model import Fold, ModelError
from studio_delta_fixtures import DELTA, SYSTEM

DAY = date(2026, 12, 6)

BETA = '''\
base = "../../../knowledge/architecture/design-model.toml"
feature = "beta"
title = "Beta"
summary = "views reports"

[[story]]
id = "US-1"
title = "View"

[[requirement]]
id = "AC-1.1"
kind = "functional"
story = "US-1"
statement = "WHEN asked, THE tool SHALL show the report."

[[component]]
name = "viewer"
kind = "module"
summary = "shows reports"
[[component.interaction]]
to = "reporter"
label = "reads"

[[touch]]
id = "component:reporter"
change = "use"
'''

GAMMA = '''\
base = "../../../knowledge/architecture/design-model.toml"
feature = "gamma"
title = "Gamma"
summary = "archives reports"

[[component]]
name = "archive"
kind = "store"
summary = "old reports"

[[touch]]
id = "component:reporter"
change = "modify"
[[touch.interaction]]
to = "archive"
label = "archives"
'''


def alpha(text: str = DELTA) -> str:
    return text.replace('feature = "demo"', 'feature = "alpha"', 1)


def snapshot(root: Path) -> Path:
    return root / "knowledge" / "architecture" / "design-model.toml"


def write_system(root: Path, text: str = SYSTEM) -> Path:
    path = snapshot(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_feature(root: Path, name: str, text: str) -> Path:
    path = root / "roadmap" / "specs" / name / "design-model.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def log_path(root: Path) -> Path:
    return snapshot(root).parent / "folds.toml"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(fold_mod, "_today", lambda: DAY)
    write_system(tmp_path)
    write_feature(tmp_path, "alpha", alpha())
    return tmp_path


# ── recording (AC-10.1) ───────────────────────────────────────────────────────

def test_folding_appends_the_feature_the_day_and_both_checksums(repo):
    entry = fold(repo, "alpha")
    a = parse_model(repo / "roadmap/specs/alpha/design-model.toml")
    assert entry == Fold("alpha", DAY, checksum(structure(a)), checksum(structure(load_model(snapshot(repo)))))
    assert fold_log(snapshot(repo)) == [entry]


def test_the_fold_log_is_written_in_its_exact_bytes(repo):
    a = fold(repo, "alpha")
    write_feature(repo, "gamma", GAMMA)
    g = fold(repo, "gamma")
    text = log_path(repo).read_text(encoding="utf-8")
    assert text.startswith("# ") and text.endswith("\n") and not text.endswith("\n\n")
    body = text[text.index("[[fold]]"):]
    assert body == (
        f'[[fold]]\nfeature = "alpha"\nfolded_on = 2026-12-06\nchecksum = "{a.checksum}"\nparent = "{a.parent}"\n\n'
        f'[[fold]]\nfeature = "gamma"\nfolded_on = 2026-12-06\nchecksum = "{g.checksum}"\nparent = "{g.parent}"\n')


def test_a_rewrite_keeps_the_logs_header(repo):
    fold(repo, "alpha")
    text = log_path(repo).read_text(encoding="utf-8")
    log_path(repo).write_text("# a custom header\n# kept\n" + text[text.index("\n[[fold]]"):], encoding="utf-8")
    write_feature(repo, "gamma", GAMMA)
    fold(repo, "gamma")
    assert log_path(repo).read_text(encoding="utf-8").startswith("# a custom header\n# kept\n\n[[fold]]")


# ── deriving the system model (AC-10.2) ──────────────────────────────────────

def test_after_a_fold_a_later_feature_touches_what_it_added(repo):
    beta = write_feature(repo, "beta", BETA)
    with pytest.raises(ModelError, match="reporter"):
        load_model(beta)
    fold(repo, "alpha")
    m = load_model(beta)
    assert "component:reporter" in {f"component:{c.name}" for c in m.system.components}
    assert focus_set(m)["component:reporter"] == "use"


def test_after_a_fold_redefining_what_it_added_fails(repo):
    fold(repo, "alpha")
    clash = BETA.replace('name = "viewer"', 'name = "reporter"').replace('to = "reporter"', 'to = "core"')
    with pytest.raises(ModelError, match="component 'reporter' is already in the system model"):
        load_model(write_feature(repo, "beta", clash))


def test_folds_apply_in_order(repo):
    fold(repo, "alpha")
    write_feature(repo, "gamma", GAMMA)
    fold(repo, "gamma")
    specs = repo / "roadmap" / "specs"
    system = system_model(snapshot(repo), specs)
    reporter = next(c for c in system.components if c.name == "reporter")
    assert [i.to_component for i in reporter.interactions] == ["store", "archive"]
    assert "archive" not in {c.name for c in system_model(snapshot(repo), specs, before="gamma").components}
    assert {c.name for c in system_model(snapshot(repo), specs, before="alpha").components} == \
        {c.name for c in load_model(snapshot(repo)).components}


def test_the_fold_step_keeps_the_system_and_drops_the_features_own_tables(repo):
    a = load_model(repo / "roadmap/specs/alpha/design-model.toml")
    nxt = fold_step(a)
    assert (nxt.feature, nxt.title, nxt.base, nxt.system) == ("architecture", "System", None, None)
    assert nxt.stories == () and nxt.requirements == () and nxt.touches == ()
    assert [d.id for d in nxt.decisions] == ["storage", "report-format"]
    assert "reporter" in {c.name for c in nxt.components}


def test_a_before_the_log_does_not_list_fails(repo):
    with pytest.raises(ModelError, match="'nope' is not in the fold log"):
        system_model(snapshot(repo), repo / "roadmap" / "specs", before="nope")


# ── a folded feature checks its own fold (AC-10.3, AC-10.4) ──────────────────

def test_a_folded_feature_loads_against_the_system_before_its_fold(repo):
    path = repo / "roadmap/specs/alpha/design-model.toml"
    blocks = generate_specs(load_model(path)).blocks
    fold(repo, "alpha")
    m = load_model(path)
    assert focus_set(m)["component:reporter"] == "new"
    assert "reporter" not in {c.name for c in m.system.components}
    assert generate_specs(m).blocks == blocks


@pytest.mark.parametrize("old,new", [
    ('name = "reporter"', 'name = "reports"'),
    ('kind = "module"\nsummary = "the new reporter"', 'kind = "service"\nsummary = "the new reporter"'),
])
def test_a_structural_edit_to_a_folded_feature_fails_naming_it_and_its_day(repo, old, new):
    fold(repo, "alpha")
    path = repo / "roadmap/specs/alpha/design-model.toml"
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new).replace("component:reporter", "component:reports")
                    if "reports" in new else text.replace(old, new), encoding="utf-8")
    with pytest.raises(ModelError, match=r"fold 'alpha' \(2026-12-06\).*no longer matches"):
        load_model(path)


def test_a_prose_edit_to_a_folded_feature_passes(repo):
    fold(repo, "alpha")
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8").replace("the new reporter", "a reporter, reworded")
                    .replace("SHALL report.", "SHALL report, promptly."), encoding="utf-8")
    load_model(path)


def test_a_structural_edit_to_the_snapshot_fails_naming_the_snapshot(repo):
    fold(repo, "alpha")
    write_system(repo, SYSTEM.replace('label = "reads"', 'label = "scans"'))
    with pytest.raises(ModelError, match=r"the snapshot .*design-model.toml changed since fold 'alpha' \(2026-12-06\)"):
        load_model(repo / "roadmap/specs/alpha/design-model.toml")


def test_a_later_feature_names_the_snapshot_when_it_changed_under_the_first_fold(repo):
    fold(repo, "alpha")
    write_system(repo, SYSTEM.replace('label = "reads"', 'label = "scans"'))
    with pytest.raises(ModelError, match=r"the snapshot .*design-model.toml changed since fold 'alpha' \(2026-12-06\)"):
        load_model(write_feature(repo, "beta", BETA))


def test_a_prose_edit_to_the_snapshot_passes(repo):
    fold(repo, "alpha")
    write_system(repo, SYSTEM.replace('summary = "the core"', 'summary = "the core, reworded"'))
    load_model(repo / "roadmap/specs/alpha/design-model.toml")


def test_a_later_feature_fails_when_an_earlier_fold_changed(repo):
    fold(repo, "alpha")
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8").replace('label = "reads"', 'label = "scans"'), encoding="utf-8")
    with pytest.raises(ModelError, match=r"fold 'alpha' \(2026-12-06\)"):
        load_model(write_feature(repo, "beta", BETA))


def test_both_mismatches_are_reported_in_one_error(repo):
    fold(repo, "alpha")
    write_system(repo, SYSTEM.replace('label = "writes"', 'label = "saves"'))
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8").replace('label = "reads"', 'label = "scans"'), encoding="utf-8")
    with pytest.raises(ModelError) as e:
        load_model(path)
    assert "the snapshot" in str(e.value) and "the feature's structure" in str(e.value)


# ── refusals and refolds (AC-10.5, AC-10.7) ──────────────────────────────────

def _refuses(repo, feature, match):
    before = log_path(repo).read_bytes() if log_path(repo).exists() else None
    with pytest.raises(ModelError, match=match):
        fold(repo, feature)
    assert (log_path(repo).read_bytes() if log_path(repo).exists() else None) == before


def test_folding_a_feature_without_a_base_changes_nothing(repo):
    write_feature(repo, "plain", alpha().replace('base = "../../../knowledge/architecture/design-model.toml"\n', "")
                  .replace('feature = "alpha"', 'feature = "plain"')
                  .replace("[[touch]]\nid = \"component:core\"\nchange = \"modify\"\nnote = \"calls the reporter\"\n", "")
                  .replace('to = "store"', 'to = "reporter"').replace(', "component:core"', ""))
    _refuses(repo, "plain", "has no base")


@pytest.mark.parametrize("name", ["alpha/", "./alpha", "../specs/alpha"])
def test_folding_a_name_that_is_not_a_plain_directory_name_changes_nothing(repo, name):
    _refuses(repo, name, "not a plain directory name")


def test_folding_a_broken_feature_changes_nothing(repo):
    write_feature(repo, "beta", BETA)  # reporter is not in the system yet
    _refuses(repo, "beta", "reporter")


def test_folding_a_feature_that_is_not_the_last_fold_changes_nothing(repo):
    fold(repo, "alpha")
    write_feature(repo, "gamma", GAMMA)
    fold(repo, "gamma")
    _refuses(repo, "alpha", "not the last fold")


def test_refolding_the_last_fold_re_records_it_after_a_structural_edit(repo, monkeypatch):
    first = fold(repo, "alpha")
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8").replace('label = "reads"', 'label = "scans"'), encoding="utf-8")
    monkeypatch.setattr(fold_mod, "_today", lambda: date(2026, 12, 7))
    again = fold(repo, "alpha")
    assert again.checksum != first.checksum and again.parent == first.parent and again.folded_on == date(2026, 12, 7)
    assert fold_log(snapshot(repo)) == [again]
    load_model(path)


def test_refolding_after_a_rebase_onto_a_newer_fold_re_records_the_parent(repo):
    alpha_entry = fold(repo, "alpha")
    log_path(repo).unlink()  # main folded gamma meanwhile; gamma needs nothing from alpha
    write_feature(repo, "gamma", GAMMA.replace('id = "component:reporter"', 'id = "component:core"'))
    gamma_entry = fold(repo, "gamma")
    write_fold_log(snapshot(repo), [gamma_entry, alpha_entry])  # the rebase: alpha's entry lands after gamma's
    path = repo / "roadmap/specs/alpha/design-model.toml"
    with pytest.raises(ModelError, match=r"fold 'alpha' \(2026-12-06\): the system model before it no longer matches"):
        load_model(path)
    again = fold(repo, "alpha")
    assert again.checksum == alpha_entry.checksum and again.parent != alpha_entry.parent
    assert fold_log(snapshot(repo)) == [gamma_entry, again]
    load_model(path)


# ── the fold log and its inputs ───────────────────────────────────────────────

@pytest.mark.parametrize("entry,match", [
    ('feature = "alpha"\nfolded_on = 2026-12-06\nchecksum = "sha256:00"\n', "missing 'parent'"),
    ('feature = "alpha"\nfolded_on = "2026-12-06"\nchecksum = "sha256:00"\nparent = "sha256:00"\n', "folded_on"),
    ('feature = "alpha"\nfolded_on = 2026-12-06\nchecksum = "sha256:00"\nparent = "sha256:00"\nby = "me"\n',
     "unknown key 'by'"),
    ('feature = "../x"\nfolded_on = 2026-12-06\nchecksum = "sha256:00"\nparent = "sha256:00"\n',
     "not a plain directory name"),
    ('feature = ".."\nfolded_on = 2026-12-06\nchecksum = "sha256:00"\nparent = "sha256:00"\n',
     "not a plain directory name"),
])
def test_the_fold_log_rejects_a_malformed_entry(repo, entry, match):
    log_path(repo).write_text("[[fold]]\n" + entry, encoding="utf-8")
    with pytest.raises(ModelError, match=f"folds.toml.*{match}"):
        fold_log(snapshot(repo))


GOOD = "sha256:" + "0" * 64


@pytest.mark.parametrize("text,match", [
    ("fold = [1]\n", "fold 1: not a table"),
    ("fold = 1\n", "must be an array of tables"),
    (f'[[fold]]\nfeature = "alpha"\nfolded_on = 2026-12-06T10:00:00\nchecksum = "{GOOD}"\nparent = "{GOOD}"\n',
     "folded_on must be a TOML local date"),
    (f'[[fold]]\nfeature = "alpha"\nfolded_on = 2026-12-06\nchecksum = "sha256:00"\nparent = "{GOOD}"\n',
     "checksum must be sha256"),
    ('by = "me"\n', "unknown key 'by'"),
])
def test_the_fold_log_rejects_a_malformed_file(repo, text, match):
    log_path(repo).write_text(text, encoding="utf-8")
    with pytest.raises(ModelError, match=f"folds.toml.*{match}"):
        fold_log(snapshot(repo))


def test_the_fold_log_rejects_a_duplicate_feature(repo):
    entry = fold(repo, "alpha")
    write_fold_log(snapshot(repo), [entry, entry])
    with pytest.raises(ModelError, match="folds.toml.*'alpha' is folded twice"):
        fold_log(snapshot(repo))


def test_a_missing_folded_feature_names_its_fold(repo):
    fold(repo, "alpha")
    (repo / "roadmap/specs/alpha/design-model.toml").unlink()
    with pytest.raises(ModelError, match=r"fold 'alpha' \(2026-12-06\).*not found"):
        load_model(write_feature(repo, "beta", BETA))


@pytest.mark.parametrize("old,new,match", [
    ('base = "../../../knowledge/architecture/design-model.toml"\n', "", "has no base"),
    ('base = "../../../knowledge/architecture/design-model.toml"', 'base = "../../../elsewhere/design-model.toml"',
     "names another snapshot"),
])
def test_a_folded_model_must_keep_its_base(repo, old, new, match):
    fold(repo, "alpha")
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")
    with pytest.raises(ModelError, match=rf"fold 'alpha' \(2026-12-06\).*{match}"):
        load_model(write_feature(repo, "beta", BETA))


@pytest.mark.parametrize("table", ['[[story]]\nid = "US-1"\ntitle = "x"\n',
                                   '[[requirement]]\nid = "N-1"\nkind = "non-functional"\ncategory = "cost"\n'
                                   'statement = "cheap"\n'])
def test_a_snapshot_with_stories_or_requirements_fails(repo, table):
    write_system(repo, SYSTEM + "\n" + table)
    with pytest.raises(ModelError, match="a snapshot has no stories or requirements"):
        load_model(repo / "roadmap/specs/alpha/design-model.toml")


# ── the structure and its checksum ───────────────────────────────────────────

TINY = '''\
base = "../../../knowledge/architecture/design-model.toml"
feature = "tiny"
title = "Tiny"
summary = "pins the canonical JSON"

[[story]]
id = "US-1"
title = "A story"

[[requirement]]
id = "AC-1.1"
kind = "functional"
story = "US-1"
statement = "THE tool SHALL be tiny."

[[component]]
name = "zeta"
kind = "module"
summary = "z"
context = "Café"
[[component.interaction]]
to = "core"
label = "calls"

[[entity]]
name = "Note"
summary = "n"
fields = [{ name = "text", type = "str" }, { name = "at", type = "datetime", optional = true }]
[[entity.relationship]]
to = "Record"
kind = "references"
label = "record"

[[decision]]
id = "tiny-one"
title = "t"
status = "open"
affects = ["entity:Note", "component:zeta"]

[[touch]]
id = "component:core"
change = "use"
note = "n"
[[touch.interaction]]
to = "zeta"
label = "feeds"
'''

TINY_JSON = (
    '{"components":[{"context":"Café","interactions":[{"label":"calls","to":"core"}],"kind":"module","name":"zeta"}],'
    '"decisions":[{"affects":["component:zeta","entity:Note"],"id":"tiny-one"}],'
    '"entities":[{"context":null,"fields":["at","text"],"name":"Note",'
    '"relationships":[{"kind":"references","label":"record","to":"Record"}]}],'
    '"requirements":["AC-1.1"],"stories":["US-1"],"touches":[{"change":"use","id":"component:core","interactions":[{"label":"feeds","to":"zeta"}]}]}')


def test_the_canonical_json_is_pinned(repo):
    assert fold_mod.canonical(structure(parse_model(write_feature(repo, "tiny", TINY)))) == TINY_JSON.encode("utf-8")


def test_a_golden_checksum_pins_the_canonical_json(repo):
    import hashlib
    got = checksum(structure(parse_model(write_feature(repo, "tiny", TINY))))
    assert got == "sha256:" + hashlib.sha256(TINY_JSON.encode("utf-8")).hexdigest()
    assert got == "sha256:b9dbf623a292046bad3e10a37fa0daed901d99c2cd3685cf22e03af751c5c3fd"


def test_reordering_tables_and_editing_prose_keep_the_checksum(repo):
    reordered = TINY.replace('[[decision]]', '[[decisionX]]')
    head, _, rest = reordered.partition("[[component]]")
    comp, _, rest2 = ("[[component]]" + rest).partition("[[entity]]")
    reordered = (head + "[[entity]]" + rest2.split("[[decisionX]]")[0] + comp
                 + "[[decisionX]]" + rest2.split("[[decisionX]]")[1]).replace("[[decisionX]]", "[[decision]]")
    reordered = reordered.replace('{ name = "text", type = "str" }, { name = "at", type = "datetime", optional = true }',
                                  '{ name = "at", type = "a timestamp", optional = true }, { name = "text", type = "str" }')
    reordered = reordered.replace('summary = "z"', 'summary = "zed"').replace('status = "open"', 'status = "accepted"')
    a = checksum(structure(parse_model(write_feature(repo, "tiny", TINY))))
    b = checksum(structure(parse_model(write_feature(repo, "tiny", reordered))))
    assert a == b


def test_structure_takes_a_parsed_model_not_an_overlaid_one(repo):
    with pytest.raises(ValueError, match="parsed"):
        structure(load_model(repo / "roadmap/specs/alpha/design-model.toml"))


def test_the_system_form_covers_the_whole_system(repo):
    s = structure(load_model(snapshot(repo)))
    assert set(s) == {"components", "entities", "decisions"}
    assert sorted(c["name"] for c in s["components"]) == sorted(c.name for c in load_model(snapshot(repo)).components)
    assert s["components"] == sorted(s["components"], key=fold_mod.canonical), "objects sort by their canonical text"


def test_overlay_lays_a_feature_over_the_system(repo):
    system = load_model(snapshot(repo))
    m = overlay(system, parse_model(repo / "roadmap/specs/alpha/design-model.toml"))
    assert [c.name for c in m.components] == ["user", "cli", "core", "store", "other", "reporter"]
    assert m.system is system


# ── caching and scale ─────────────────────────────────────────────────────────

def test_the_system_model_is_cached_by_its_inputs(repo):
    fold(repo, "alpha")
    specs = repo / "roadmap" / "specs"
    first = system_model(snapshot(repo), specs)
    assert system_model(snapshot(repo), specs) is first
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    second = system_model(snapshot(repo), specs)
    assert second is not first, "a folded model changed"
    write_system(repo, SYSTEM.replace('summary = "the core"', 'summary = "the core, reworded"'))
    third = system_model(snapshot(repo), specs)
    assert third is not second, "the snapshot changed"
    log_path(repo).write_text(log_path(repo).read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert system_model(snapshot(repo), specs) is not third, "the log changed"


def _synthetic(k: int, components: int, entities: int, fields: int, decisions: int, requirements: int) -> str:
    """A feature of the dog-food model's size whose names are its own."""
    out = ['base = "../../../knowledge/architecture/design-model.toml"', f'feature = "f{k:02d}"',
           f'title = "Feature {k}"', 'summary = """', "A synthetic feature, sized like spec-studio's model, "
           "with prose long enough to parse like it.\"\"\"", "",
           '[[story]]', 'id = "US-1"', 'title = "Do the thing"', 'summary = "Because it matters to the engineer."']
    for r in range(requirements):
        out += ["", "[[requirement]]", f'id = "AC-1.{r + 1}"', 'kind = "functional"', 'story = "US-1"',
                'statement = "WHEN the engineer acts on the feature, THE tool SHALL respond with the result, '
                'naming the element it changed and why."']
    for c in range(components):
        out += ["", "[[component]]", f'name = "f{k}-c{c}"', 'kind = "module"',
                'summary = "a component that does one well-described thing for the feature"', 'context = "Ctx"']
        if c:
            out += ["[[component.interaction]]", f'to = "f{k}-c{c - 1}"', 'label = "calls"']
    out += ["[[component.interaction]]", 'to = "core"', 'label = "uses"']
    for e in range(entities):
        fl = ", ".join(f'{{ name = "x{i}", type = "list[Thing]" }}' for i in range(fields))
        out += ["", "[[entity]]", f'name = "F{k}E{e}"', 'summary = "an entity of the feature"', f"fields = [{fl}]"]
        if e:
            out += ["[[entity.relationship]]", f'to = "F{k}E{e - 1}"', 'kind = "has-many"', 'label = "x0"']
    for d in range(decisions):
        out += ["", "[[decision]]", f'id = "f{k}-d{d}"', 'title = "a decision"', 'status = "accepted"',
                f'affects = ["component:f{k}-c{d % components}"]']
    out += ["", "[[touch]]", 'id = "component:core"', 'change = "use"']
    return "\n".join(out) + "\n"


def test_a_feature_loads_quickly_after_many_folds(repo):
    """Metrics, Fold load time: a feature with 50 dog-food-sized folds before it loads in < 1 s."""
    m = parse_model(Path(__file__).parents[1] / "roadmap/specs/spec-studio/design-model.toml")
    size = dict(components=len(m.components), entities=len(m.entities),
                fields=max(1, sum(len(e.fields) for e in m.entities) // len(m.entities)),
                decisions=len(m.decisions), requirements=len(m.requirements))
    (repo / "roadmap/specs/alpha").rename(repo / "roadmap/specs/zz-alpha")  # keep the specs dir to the folds
    system, entries = load_model(snapshot(repo)), []
    for k in range(50):
        parsed = parse_model(write_feature(repo, f"f{k:02d}", _synthetic(k, **size)))
        entries.append(Fold(f"f{k:02d}", DAY, checksum(structure(parsed)), checksum(structure(system))))
        system = fold_step(overlay(system, parsed))
    write_fold_log(snapshot(repo), entries)
    inflight = write_feature(repo, "zz-new", BETA.replace('feature = "beta"', 'feature = "zz-new"')
                             .replace('to = "reporter"', 'to = "core"').replace("component:reporter", "component:core"))
    fold_mod.clear_cache()
    start = time.perf_counter()
    m = load_model(inflight)
    elapsed = time.perf_counter() - start
    assert len(m.system.components) == len(system.components)
    assert elapsed < 1.0, f"a feature over 50 folds loaded in {elapsed:.2f} s"


# ── the CLI (AC-10.1, AC-10.5) ────────────────────────────────────────────────

def test_the_fold_command_prints_the_entry(repo, monkeypatch, capsys):
    from foundry.cli import main
    monkeypatch.chdir(repo)
    assert main(["studio", "alpha", "--fold"]) == 0
    assert capsys.readouterr().out.strip() == f"folded alpha on 2026-12-06: {fold_log(snapshot(repo))[0].checksum}"


def test_the_fold_command_refuses_with_exit_2_and_changes_nothing(repo, monkeypatch, capsys):
    from foundry.cli import main
    write_feature(repo, "beta", BETA)
    monkeypatch.chdir(repo)
    assert main(["studio", "beta", "--fold"]) == 2
    assert "reporter" in capsys.readouterr().out and not log_path(repo).exists()


# ── the gate (AC-10.11) ───────────────────────────────────────────────────────

def write_board(root: Path, status: str, spec: str = "`roadmap/specs/alpha/`") -> None:
    (root / "roadmap" / "ROADMAP.md").write_text(
        "# Board\n\n| Id | Work | Status | Spec | Depends on |\n|---|---|---|---|---|\n"
        f"| alpha | The alpha feature | {status} | {spec} | — |\n", encoding="utf-8")


@pytest.mark.parametrize("status", ["Done — merged 2026-12-06", "**Done** (2026-12-06)"])
def test_a_done_roadmap_card_whose_feature_is_unfolded_fails_the_gate(repo, status):
    from foundry.gate import folds as folds_gate
    write_board(repo, status)
    ok, findings = folds_gate.check(repo)
    assert not ok and any("roadmap card 'alpha'" in f and "--fold" in f for f in findings), findings
    fold(repo, "alpha")
    assert folds_gate.check(repo) == (True, [])


@pytest.mark.parametrize("status,spec", [
    ("In progress", "`roadmap/specs/alpha/`"),  # not Done
    ("Done", "`roadmap/specs/foundry-core/`"),  # no design model there
    ("Done", "—"),  # names no spec directory
])
def test_the_done_card_check_spares_what_it_does_not_cover(repo, status, spec):
    from foundry.gate import folds as folds_gate
    write_board(repo, status, spec)
    assert folds_gate.check(repo) == (True, [])


def test_the_done_card_check_spares_a_design_model_without_a_base(repo):
    from foundry.gate import folds as folds_gate
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8").replace('base = "../../../knowledge/architecture/design-model.toml"\n', ""),
                    encoding="utf-8")
    write_board(repo, "Done")
    assert folds_gate.check(repo) == (True, [])


def test_the_done_card_check_runs_in_the_gate_suite():
    from foundry.gate import folds as folds_gate
    from foundry.gate.suite import CHECKS
    assert folds_gate.check in CHECKS


def test_the_gate_prints_a_model_error_whole(repo):
    from foundry.gate import generated as generated_gate
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8").replace('feature = "alpha"', 'feature = "wrong"')
                    .replace("THE tool SHALL keep reports small.", "Reports stay small."), encoding="utf-8")
    ok, findings = generated_gate.check(repo)
    text = "\n".join(findings)
    assert not ok and "differs from its directory" in text and "must be EARS" in text, text


# ── the server (AC-10.3, AC-10.6) ─────────────────────────────────────────────

def test_the_version_changes_when_a_fold_input_does(repo):
    from foundry.studio.server import Studio
    write_feature(repo, "beta", BETA)
    fold(repo, "alpha")
    s = Studio(repo, "beta")
    v = s.version()
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert s.version() != v
    v = s.version()
    log_path(repo).write_text(log_path(repo).read_text(encoding="utf-8") + "\n", encoding="utf-8")
    assert s.version() != v


def test_the_source_route_serves_the_folded_models(repo):
    from foundry.studio.server import Studio
    write_feature(repo, "beta", BETA)
    fold(repo, "alpha")
    assert "reporter" in Studio(repo, "beta").source("roadmap/specs/alpha/design-model.toml")
    assert Studio(repo, "alpha").source("roadmap/specs/beta/design-model.toml") is None, "only the folds before it"


def test_a_definition_points_to_the_fold_that_added_it(repo):
    from foundry.studio.locate import definitions
    beta = write_feature(repo, "beta", BETA)
    fold(repo, "alpha")
    defs = definitions(load_model(beta), beta, repo)
    assert defs["component:reporter"].startswith("roadmap/specs/alpha/design-model.toml:")
    assert defs["component:core"].startswith("knowledge/architecture/design-model.toml:")
    assert defs["component:viewer"].startswith("roadmap/specs/beta/design-model.toml:")


def test_a_definition_points_to_the_latest_fold_that_defines_it(repo):
    from foundry.studio.locate import definitions
    fold(repo, "alpha")  # adds reporter
    head = 'base = "../../../knowledge/architecture/design-model.toml"\nfeature = "{}"\ntitle = "t"\nsummary = "s"\n'
    write_feature(repo, "drop", head.format("drop") + '\n[[touch]]\nid = "component:reporter"\nchange = "remove"\n')
    fold(repo, "drop")
    write_feature(repo, "readd", head.format("readd") + '\n[[component]]\nname = "reporter"\nkind = "service"\nsummary = "back"\n')
    fold(repo, "readd")
    later = write_feature(repo, "later", head.format("later") + '\n[[touch]]\nid = "component:reporter"\nchange = "use"\n')
    defs = definitions(load_model(later), later, repo)
    assert defs["component:reporter"].startswith("roadmap/specs/readd/design-model.toml:"), defs["component:reporter"]


needs_dot = pytest.mark.skipif(__import__("shutil").which("dot") is None and not __import__("os").environ.get("CI"),
                               reason="Graphviz dot not installed (CI installs it)")


@needs_dot
def test_the_state_carries_the_fold_and_the_folded_files(repo):
    from foundry.studio.server import Studio
    write_feature(repo, "beta", BETA)
    entry = fold(repo, "alpha")
    a, b = Studio(repo, "alpha").state(), Studio(repo, "beta").state()
    assert a["error"] is None and b["error"] is None, (a["error"], b["error"])
    assert a["fold"] == {"folded_on": "2026-12-06", "checksum": entry.checksum} and "fold" not in b
    assert a["files"]["folded"] == [] and b["files"]["folded"] == ["roadmap/specs/alpha/design-model.toml"]
    assert b["files"]["base"] == "knowledge/architecture/design-model.toml"


@needs_dot
def test_a_fold_input_change_logs_a_model_reload(repo):
    from foundry.studio.events import EventLog
    from foundry.studio.server import Studio
    beta = write_feature(repo, "beta", BETA)
    fold(repo, "alpha")
    s = Studio(repo, "beta")
    s.state()
    reloads = lambda: [e for e in EventLog(beta.parent).read(0)[0] if e["event"] == "model.reloaded"]
    n = len(reloads())
    path = repo / "roadmap/specs/alpha/design-model.toml"
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")
    s.state()
    assert len(reloads()) == n + 1


# ── dog-food: spec-studio is folded (T8) ──────────────────────────────────────

def test_spec_studio_is_folded_with_its_own_structure():
    """T8: spec-studio folds as its merging PR's last commit; its fold holds its structure."""
    root = Path(__file__).resolve().parents[1]
    path = root / "roadmap/specs/spec-studio/design-model.toml"
    entry = next((f for f in fold_log(root / "knowledge/architecture/design-model.toml") if f.feature == "spec-studio"),
                 None)
    assert entry is not None, "run: uv run foundry studio spec-studio --fold"
    assert entry.checksum == checksum(structure(parse_model(path)))
    load_model(path)  # checks its own fold against the system before it


def test_the_derivations_checksum_equals_the_structures(repo):
    """system_model checks parents from per-element text memoized across folds; it must equal
    checksum(structure(system)), non-ASCII and removals included."""
    write_system(repo, SYSTEM.replace('summary = "the core"', 'summary = "the core"\ncontext = "Café"')
                 + '\n[[entity]]\nname = "Zed"\nsummary = "z"\nfields = [{ name = "b", type = "x" }, { name = "a", type = "y" }]\n'
                   '[[entity.relationship]]\nto = "Record"\nkind = "references"\nlabel = "rec"\n')
    fold(repo, "alpha")
    write_feature(repo, "gamma", GAMMA)
    fold(repo, "gamma")
    head = 'base = "../../../knowledge/architecture/design-model.toml"\nfeature = "drop"\ntitle = "t"\nsummary = "s"\n'
    write_feature(repo, "drop", head + '\n[[touch]]\nid = "entity:Record"\nchange = "remove"\n')
    fold(repo, "drop")
    system = system_model(snapshot(repo), repo / "roadmap" / "specs")
    memo = fold_mod._Memo()
    assert fold_mod._system_checksum(system, memo) == checksum(structure(system))
    assert fold_mod._system_checksum(system, memo) == checksum(structure(system)), "a warm memo agrees"
