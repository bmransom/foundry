"""spec-studio US-6: a feature model is a delta on the system model, linked by element id."""

from __future__ import annotations

import pytest

from foundry.studio.focus import focus_set, focus_tiers
from foundry.studio.load import load_model
from foundry.studio.model import ModelError
from studio_delta_fixtures import DELTA, SYSTEM, write_delta


def test_a_delta_merges_onto_its_system_model(tmp_path):
    m = load_model(write_delta(tmp_path))
    assert [c.name for c in m.components] == ["user", "cli", "core", "store", "other", "reporter"]
    assert m.system is not None and m.system.feature == "architecture"
    assert [d.id for d in m.decisions] == ["storage", "report-format"]


def test_the_focus_set_is_what_the_feature_defines_plus_its_touches(tmp_path):
    fs = focus_set(load_model(write_delta(tmp_path)))
    assert fs["component:reporter"] == "new"
    assert fs["interaction:reporter->store"] == "new"
    assert fs["decision:report-format"] == "new"
    assert fs["component:core"] == "modify"
    assert "component:cli" not in fs and "component:store" not in fs


def test_tiers_split_change_impact_and_context(tmp_path):
    t = focus_tiers(load_model(write_delta(tmp_path)), "architecture")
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
    assert focus_set(m) == {} and focus_tiers(m, "architecture") == {}


@pytest.mark.parametrize("old,new,message", [
    ('id = "component:core"\nchange', 'id = "component:nope"\nchange', r"touch 'component:nope' .*system model"),
    ('name = "reporter"', 'name = "core"', r"component 'core' is already in the system model; touch it instead"),
    ('touches = ["component:reporter", "component:core"]', 'touches = ["component:cli"]',
     r"requirement 'AC-1.1'.*'component:cli' is outside the feature's focus set"),
    ('affects = ["component:reporter", "component:core"]', 'affects = ["component:other"]',
     r"decision 'report-format'.*'component:other' is outside the feature's focus set"),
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


def test_a_component_touch_may_add_outgoing_interactions(tmp_path):
    delta = DELTA.replace('note = "calls the reporter"\n',
                          'note = "calls the reporter"\n[[touch.interaction]]\nto = "reporter"\nlabel = "asks for a report"\n')
    m = load_model(write_delta(tmp_path, delta))
    core = next(c for c in m.components if c.name == "core")
    assert [(i.from_component, i.to_component) for i in core.interactions] == [("core", "store"), ("core", "reporter")]
    assert focus_set(m)["interaction:core->reporter"] == "new"


def test_only_a_component_touch_adds_interactions(tmp_path):
    delta = DELTA + '\n[[touch]]\nid = "entity:Record"\nchange = "use"\n[[touch.interaction]]\nto = "reporter"\nlabel = "x"\n'
    with pytest.raises(ModelError, match=r"only a component touch may add interactions"):
        load_model(write_delta(tmp_path, delta))


def test_a_declared_use_stops_the_impact_walk(tmp_path):
    # reporter now writes to a new log the cli reads; cli is declared `use`, so user
    # (who only reaches the log through cli) is not impacted through it
    delta = DELTA.replace('[[touch]]\nid = "component:core"\nchange = "modify"\nnote = "calls the reporter"\n', '') \
        .replace('affects = ["component:reporter", "component:core"]', 'affects = ["component:reporter"]') \
        .replace('touches = ["component:reporter", "component:core"]', 'touches = ["component:reporter"]') + '''
[[touch]]
id = "component:cli"
change = "use"
[[touch.interaction]]
to = "reporter"
label = "shows reports"
'''
    t = focus_tiers(load_model(write_delta(tmp_path, delta)), "architecture")
    assert t["component:cli"] == "impact", "a used element that depends on a change is still impacted"
    assert "component:user" not in t, "the walk stops at a declared use"


def test_a_touch_interaction_is_owned_by_the_component_it_names(tmp_path):
    """Interaction.from_component is the owning component's name, for a touch too."""
    delta = DELTA.replace('note = "calls the reporter"\n', 'note = "calls the reporter"\n[[touch.interaction]]\nto = "reporter"\nlabel = "reports"\n')
    m = load_model(write_delta(tmp_path, delta))
    assert [(i.from_component, i.to_component) for t in m.touches for i in t.interactions] == [("core", "reporter")]


def test_a_touch_names_a_component_entity_or_field(tmp_path):
    """Focus, decorations, and Changes work on design cards; an edge changes through its owner."""
    delta = DELTA + '\n[[touch]]\nid = "interaction:core->store"\nchange = "modify"\n'
    with pytest.raises(ModelError, match=r"interaction:core->store.*component, an entity, or a field"):
        load_model(write_delta(tmp_path, delta))


def test_touching_the_same_element_twice_is_rejected_naming_it(tmp_path):
    """AC-6.11: a second touch would silently overwrite the first's change."""
    twice = DELTA + '\n[[touch]]\nid = "component:core"\nchange = "use"\n'
    with pytest.raises(ModelError, match=r"touch 'component:core' appears twice"):
        load_model(write_delta(tmp_path, twice))
