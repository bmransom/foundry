"""spec-studio US-6: a feature model is a delta on the system model, linked by element id."""

from __future__ import annotations

import pytest

from foundry.studio.focus import focus_set, tiers
from foundry.studio.load import load_model
from foundry.studio.model import ModelError
from studio_delta_fixtures import DELTA, SYSTEM, write_delta


def test_a_delta_merges_onto_its_system_model(tmp_path):
    m = load_model(write_delta(tmp_path))
    assert [c.name for c in m.components] == ["user", "cli", "core", "store", "other", "reporter"]
    assert m.system is not None and m.system.feature == "architecture"
    assert [d.id for d in m.decisions] == ["storage", "fmt"]


def test_the_focus_set_is_what_the_feature_defines_plus_its_touches(tmp_path):
    fs = focus_set(load_model(write_delta(tmp_path)))
    assert fs["component:reporter"] == "new"
    assert fs["interaction:reporter->store"] == "new"
    assert fs["decision:fmt"] == "new"
    assert fs["component:core"] == "modify"
    assert "component:cli" not in fs and "component:store" not in fs


def test_tiers_split_change_impact_and_context(tmp_path):
    t = tiers(load_model(write_delta(tmp_path)), "architecture")
    assert t == {
        "component:reporter": "change", "component:core": "change",
        "component:cli": "impact", "component:user": "impact",  # depend on core, directly or not
        "component:store": "context",  # a change depends on it
    }, "other is unrelated, so it has no tier"


def test_a_model_without_a_base_has_no_focus(tmp_path):
    path = tmp_path / "knowledge" / "architecture" / "design-model.toml"
    path.parent.mkdir(parents=True)
    path.write_text(SYSTEM)
    m = load_model(path)
    assert focus_set(m) == {} and tiers(m, "architecture") == {}


@pytest.mark.parametrize("old,new,message", [
    ('id = "component:core"\nchange', 'id = "component:nope"\nchange', r"touch 'component:nope' .*system model"),
    ('name = "reporter"', 'name = "core"', r"component 'core' is already in the system model; touch it instead"),
    ('touches = ["component:reporter", "component:core"]', 'touches = ["component:cli"]',
     r"requirement 'AC-1.1'.*'component:cli' is outside the feature's focus set"),
    ('affects = ["component:reporter", "component:core"]', 'affects = ["component:other"]',
     r"decision 'fmt'.*'component:other' is outside the feature's focus set"),
    ('change = "modify"', 'change = "rewrite"', r"change 'rewrite' not one of modify, use"),
])
def test_each_delta_rule_rejects_its_defect(tmp_path, old, new, message):
    assert old in DELTA
    with pytest.raises(ModelError, match=message):
        load_model(write_delta(tmp_path, DELTA.replace(old, new, 1)))


def test_a_missing_base_names_the_path(tmp_path):
    path = write_delta(tmp_path)
    (tmp_path / "knowledge" / "architecture" / "design-model.toml").unlink()
    with pytest.raises(ModelError, match=r"base .*knowledge/architecture/design-model.toml"):
        load_model(path)


def test_a_base_may_not_itself_have_a_base(tmp_path):
    system = 'base = "elsewhere.toml"\n' + SYSTEM
    with pytest.raises(ModelError, match=r"a base model may not have its own base"):
        load_model(write_delta(tmp_path, system=system))


def test_affects_names_element_ids_of_cards(tmp_path):
    bad = DELTA.replace('affects = ["component:reporter", "component:core"]', 'affects = ["reporter"]')
    with pytest.raises(ModelError, match=r"affects 'reporter' is not an element id"):
        load_model(write_delta(tmp_path, bad))
    edge = DELTA.replace('affects = ["component:reporter", "component:core"]', 'affects = ["interaction:reporter->store"]')
    with pytest.raises(ModelError, match=r"affects must name a component, entity, or field"):
        load_model(write_delta(tmp_path, edge))
