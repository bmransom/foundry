"""spec-studio T4e: the side bar's trees and the decorations derive from the model on the
server (design.md §Interfaces `explorer_tree`), so no view builds a tree of its own."""

from __future__ import annotations

from foundry.studio.load import element_ids, load_model
from foundry.studio.tree import changes_tree, decorations, explorer_tree
from studio_delta_fixtures import write_delta
from studio_fixtures import MINIMAL, copy_sample, write_model

NAVIGABLE = ("story", "requirement", "component", "entity", "field", "decision")


def _ids(items):
    out = []
    for it in items:
        out.append(it.id)
        out += _ids(it.children)
    return out


def _find(items, item_id):
    return next(it for it in _walk(items) if it.id == item_id)


def _walk(items):
    for it in items:
        yield it
        yield from _walk(it.children)


def test_the_system_tree_holds_every_navigable_element(tmp_path):
    model = load_model(copy_sample(tmp_path))
    tree = explorer_tree(model, "system", {})
    assert [it.label for it in tree] == ["Requirements", "Architecture", "Data model", "Decisions"]
    wanted = {e for e in element_ids(model) if e.split(":")[0] in NAVIGABLE}
    assert wanted <= set(_ids(tree))


def test_the_focus_tree_keeps_focus_tier_elements_and_the_features_own_decisions(tmp_path):
    model = load_model(write_delta(tmp_path))
    ids = set(_ids(explorer_tree(model, "focus", {})))
    assert {"component:reporter", "component:core", "component:cli", "component:user", "component:store"} <= ids
    assert "component:other" not in ids, "outside every focus tier"
    assert "decision:report-format" in ids and "decision:storage" not in ids, "the base's decisions stay in the System scope"
    assert "decision:storage" in set(_ids(explorer_tree(model, "system", {})))


def test_a_decoration_follows_its_elements_focus_tier(tmp_path):
    model = load_model(write_delta(tmp_path))
    deco = decorations(model)
    assert {k: deco.get(k) for k in ("component:reporter", "component:core", "component:cli", "component:user", "component:store")} == {
        "component:reporter": "A", "component:core": "M", "component:cli": "I", "component:user": "I", "component:store": None}
    assert deco["story:US-1"] == "A" and deco["decision:report-format"] == "A" and "decision:storage" not in deco
    assert _find(explorer_tree(model, "system", {}), "component:core").decoration == "M"
    assert decorations(load_model(write_model(tmp_path / "plain"))) == {}, "no base, no delta"


def test_a_declared_use_is_decorated_u(tmp_path):
    from studio_delta_fixtures import DELTA
    delta = DELTA + '\n[[touch]]\nid = "component:other"\nchange = "use"\nnote = "reads the same store"\n'
    assert decorations(load_model(write_delta(tmp_path, delta)))["component:other"] == "U"


def test_a_requirement_is_checked_when_a_scenario_carries_its_tag(tmp_path):
    model = load_model(write_model(tmp_path))
    tree = explorer_tree(model, "system", {"AC-1.1": "features/demo.feature:3"})
    assert _find(tree, "requirement:AC-1.1").checked is True
    assert _find(tree, "requirement:NFR-1").checked is None, "an NFR is not checked by a Scenario"
    assert explorer_tree(model, "system", {}) and _find(explorer_tree(model, "system", {}), "requirement:AC-1.1").checked is False


def test_entities_hold_their_fields_and_elements_sit_in_their_context(tmp_path):
    model = load_model(copy_sample(tmp_path))
    tree = explorer_tree(model, "system", {})
    comment = _find(tree, "entity:Comment")
    assert "field:Comment.target" in [f.id for f in comment.children]
    data_model = _find(tree, "group:data-model")
    review = next(it for it in data_model.children if it.label == "Review")
    assert review.kind == "context" and "entity:Comment" in [it.id for it in review.children]


def test_the_changes_tree_groups_the_delta(tmp_path):
    model = load_model(write_delta(tmp_path))
    groups = changes_tree(model)
    assert [g.label for g in groups] == ["Added (1)", "Modified (1)", "Impacted (2)"]
    assert [(c.id, c.description) for c in groups[1].children] == [("component:core", "calls the reporter")]
    assert [(c.id, c.description) for c in groups[2].children] == [
        ("component:user", "via cli → core"), ("component:cli", "via core")], "model order"
    assert changes_tree(load_model(write_model(tmp_path / "plain", MINIMAL))) == []
