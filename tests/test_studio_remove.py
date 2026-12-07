"""spec-studio US-10: a `remove` touch retires a component or an entity (design.md §Folding,
Removing); its fold drops the element, its edges, and its ids from decisions' affects."""

from __future__ import annotations

import os
import re
import shutil
from datetime import date

import pytest

from foundry.studio import fold as fold_mod
from foundry.studio.focus import focus_set, focus_tiers
from foundry.studio.fold import fold, system_model
from foundry.studio.generate import generate_specs
from foundry.studio.load import load_model
from foundry.studio.model import ModelError
from foundry.studio.tree import changes_tree, decorations
from studio_delta_fixtures import SYSTEM, write_delta

needs_dot = pytest.mark.skipif(shutil.which("dot") is None and not os.environ.get("CI"),
                               reason="Graphviz dot not installed (CI installs it)")

HEAD = '''\
base = "../../../knowledge/architecture/design-model.toml"
feature = "demo"
title = "Drop the store"
summary = "retires the store"

[[story]]
id = "US-1"
title = "Retire"

[[requirement]]
id = "AC-1.1"
kind = "functional"
story = "US-1"
statement = "THE tool SHALL keep nothing."
'''

REMOVE_STORE = HEAD + '''
[[touch]]
id = "component:store"
change = "remove"
note = "records move elsewhere"
'''

SYSTEM_WITH_ENTITIES = SYSTEM.replace('fields = [{ name = "id", type = "str" }]',
                                    'fields = [{ name = "id", type = "str" }]\n[[entity.relationship]]\nto = "Owner"\n'
                                    'kind = "references"\nlabel = "owner"') + '''
[[entity]]
name = "Batch"
summary = "a group of records"
fields = [{ name = "size", type = "int" }]
[[entity.relationship]]
to = "Record"
kind = "has-many"
label = "records"

[[entity]]
name = "Owner"
summary = "who keeps records"

[[decision]]
id = "record-ids"
title = "Records carry ids"
status = "accepted"
affects = ["field:Record.id", "entity:Batch"]
'''

REMOVE_RECORD = HEAD + '''
[[touch]]
id = "entity:Record"
change = "remove"
'''


def elements(fs: dict) -> dict:
    """The focus set's components and entities (a feature's own stories and criteria are new too)."""
    return {k: v for k, v in fs.items() if k.startswith(("component:", "entity:"))}


def model(tmp_path, text=REMOVE_STORE, system=SYSTEM):
    return load_model(write_delta(tmp_path, text, system))


# ── a remove touch is a change (AC-10.8) ──────────────────────────────────────

def test_a_removed_element_is_a_change_whose_dependents_are_impact(tmp_path):
    m = model(tmp_path)
    assert elements(focus_set(m)) == {"component:store": "remove"}
    assert focus_tiers(m, "architecture") == {
        "component:store": "change", "component:core": "impact", "component:other": "impact",
        "component:cli": "impact", "component:user": "impact"}


def test_a_removed_component_and_its_edges_are_decorated_d(tmp_path):
    deco = decorations(model(tmp_path))
    assert deco["component:store"] == "D"
    assert deco["interaction:core->store"] == "D" and deco["interaction:other->store"] == "D"
    assert deco["component:core"] == "I"
    assert "decision:storage" not in deco, "a decision row keeps its decision's own decoration"


def test_a_removed_entity_its_fields_and_its_edges_are_decorated_d(tmp_path):
    deco = decorations(model(tmp_path, REMOVE_RECORD, SYSTEM_WITH_ENTITIES))
    assert deco["entity:Record"] == "D" and deco["field:Record.id"] == "D"
    assert deco["relationship:Batch.records"] == "D", "an edge to it"
    assert deco["relationship:Record.owner"] == "D", "an edge from it"
    assert deco["entity:Batch"] == "I"


def test_the_changes_view_lists_the_removed_group_in_order(tmp_path):
    groups = changes_tree(model(tmp_path, REMOVE_STORE.replace(
        'note = "records move elsewhere"', 'note = "records move elsewhere"\n\n[[touch]]\nid = "component:core"\n'
                                          'change = "modify"\n\n[[component]]\nname = "archive"\nkind = "store"\n'
                                          'summary = "the new home"')))
    assert [g.label.split(" (")[0] for g in groups] == ["Added", "Modified", "Removed", "Impact"]
    removed = next(g for g in groups if g.label.startswith("Removed"))
    assert [(r.id, r.description, r.decoration) for r in removed.children] == [
        ("component:store", "records move elsewhere", "D")]


@needs_dot
def test_a_removed_design_card_carries_its_change_and_badge(tmp_path):
    from foundry.studio.render import layout
    card = next(n for n in layout(model(tmp_path), "architecture")["nodes"] if n["id"] == "component:store")
    assert (card["tier"], card["change"], card["badge"]) == ("change", "remove", "Removed")


# ── the generated diagrams (AC-10.13) ─────────────────────────────────────────

def _block(m, name):
    return next(b.body for b in generate_specs(m).blocks if b.name == name)


def test_the_generated_architecture_marks_a_removed_component_and_says_so(tmp_path):
    arch = _block(model(tmp_path), "architecture")
    assert "classDef removed stroke:#cf222e,stroke-dasharray:4 3" in arch
    node = re.search(r'(\S+)\[\("store"\)\]', arch)
    assert node and f"class {node.group(1)} removed" in arch, arch
    assert "Red, dashed: existing ones it removes." in " ".join(arch.split())


def test_the_legend_and_class_stay_out_when_nothing_is_removed(tmp_path):
    from studio_delta_fixtures import DELTA
    arch = _block(load_model(write_delta(tmp_path, DELTA)), "architecture")
    assert "removed" not in arch and "Red, dashed" not in arch


def test_the_generated_class_model_marks_a_removed_entity(tmp_path):
    cls = _block(model(tmp_path, REMOVE_RECORD, SYSTEM_WITH_ENTITIES), "class-model")
    assert "<<removed>> Record" in cls


# ── the rules (AC-10.10, AC-10.12) ────────────────────────────────────────────

@pytest.mark.parametrize("text,match", [
    (HEAD + '\n[[touch]]\nid = "field:Record.id"\nchange = "remove"\n',
     r"touch 'field:Record.id'.*only a component or an entity can be removed"),
    (HEAD + '\n[[touch]]\nid = "component:store"\nchange = "remove"\n[[touch.interaction]]\nto = "core"\nlabel = "x"\n',
     r"touch 'component:store'.*a remove touch carries no interactions"),
    (REMOVE_STORE + '\n[[component]]\nname = "archive"\nkind = "store"\nsummary = "s"\n[[component.interaction]]\n'
                    'to = "store"\nlabel = "copies"\n',
     r"interaction 'archive->store'.*component 'store', which this feature removes"),
    (REMOVE_STORE + '\n[[touch]]\nid = "component:cli"\nchange = "modify"\n[[touch.interaction]]\nto = "store"\n'
                    'label = "flushes"\n',
     r"interaction 'cli->store'.*component 'store', which this feature removes"),
    (REMOVE_RECORD + '\n[[entity]]\nname = "Copy"\nsummary = "s"\n[[entity.relationship]]\nto = "Record"\n'
                     'kind = "references"\nlabel = "of"\n',
     r"relationship 'Copy.of'.*entity 'Record', which this feature removes"),
    (REMOVE_RECORD + '\n[[touch]]\nid = "field:Record.id"\nchange = "modify"\n',
     r"touch 'field:Record.id'.*a field of entity 'Record', which this feature removes"),
])
def test_each_remove_rule_rejects_its_defect(tmp_path, text, match):
    with pytest.raises(ModelError, match=match):
        model(tmp_path, text, SYSTEM_WITH_ENTITIES)


# ── the fold drops it (AC-10.9) ───────────────────────────────────────────────

@pytest.fixture
def folded(tmp_path, monkeypatch):
    monkeypatch.setattr(fold_mod, "_today", lambda: date(2026, 12, 6))

    def run(text, system=SYSTEM):
        write_delta(tmp_path, text, system)
        fold(tmp_path, "demo")
        return system_model(tmp_path / "knowledge/architecture/design-model.toml", tmp_path / "roadmap/specs")
    return run


def test_after_the_fold_a_removed_component_and_its_edges_are_gone(folded):
    s = folded(REMOVE_STORE)
    assert "store" not in {c.name for c in s.components}
    assert all(i.to_component != "store" for c in s.components for i in c.interactions)
    assert next(d for d in s.decisions if d.id == "storage").affects == ()


def test_after_the_fold_a_removed_entity_its_edges_and_its_field_ids_are_gone(folded):
    s = folded(REMOVE_RECORD, SYSTEM_WITH_ENTITIES)
    assert "Record" not in {e.name for e in s.entities}
    assert next(e for e in s.entities if e.name == "Batch").relationships == ()
    assert next(d for d in s.decisions if d.id == "record-ids").affects == ("entity:Batch",)


def test_after_the_fold_a_later_feature_cannot_touch_what_was_removed(folded, tmp_path):
    folded(REMOVE_STORE)
    later = tmp_path / "roadmap/specs/later/design-model.toml"
    later.parent.mkdir(parents=True)
    later.write_text(HEAD.replace('feature = "demo"', 'feature = "later"')
                     + '\n[[touch]]\nid = "component:store"\nchange = "use"\n', encoding="utf-8")
    with pytest.raises(ModelError, match=r"touch 'component:store' does not resolve in the system model"):
        load_model(later)


@needs_dot
def test_a_decision_left_affecting_nothing_gets_its_own_design_card(folded, tmp_path):
    from foundry.studio.render import layout
    s = folded(REMOVE_STORE)
    card = next(n for n in layout(s, "architecture")["nodes"] if n["id"] == "decision:storage")
    assert card["style"] == "decision"


def test_the_folded_remover_still_loads_and_shows_what_it_removed(folded, tmp_path):
    folded(REMOVE_STORE)
    m = load_model(tmp_path / "roadmap/specs/demo/design-model.toml")
    assert elements(focus_set(m)) == {"component:store": "remove"} and "store" in {c.name for c in m.components}
