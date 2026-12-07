"""spec-studio T2: to_dot + layout for both views (design.md §Interfaces, §Metrics).

`dot` lays the views out; the page draws them. These tests pin the layout contract: every
clickable element has a place, geometry is sane, and a missing anchor is caught.
"""

from __future__ import annotations

import os
import shutil
import time

import pytest

from foundry.studio import render
from foundry.studio.load import load_model
from foundry.studio.render import (
    RendererError, layout, layout_anchor_ids, missing_anchors, run_dot, to_dot, view_anchor_ids,
)
from studio_fixtures import SAMPLE, write_model

# Local runs without Graphviz skip; CI (which installs it) must never skip.
needs_dot = pytest.mark.skipif(
    shutil.which("dot") is None and not os.environ.get("CI"),
    reason="Graphviz dot not installed (CI installs it)",
)


def test_architecture_dot_carries_components_and_interactions(tmp_path):
    dot = to_dot(load_model(write_model(tmp_path)), "architecture")
    for element_id in ("component:api", "component:db", "interaction:api->db"):
        assert f'id="{element_id}"' in dot
    assert 'label="reads"' in dot
    assert "decision:" not in dot, "decisions ride inside their component's card"


def test_data_model_dot_groups_entities_into_their_context(tmp_path):
    text = write_model(tmp_path).read_text().replace(
        '[[entity]]\nname = "User"\n', '[[entity]]\nname = "User"\ncontext = "Accounts"\n').replace(
        '[[entity]]\nname = "Team"\n', '[[entity]]\nname = "Team"\ncontext = "Accounts"\n')
    dot = to_dot(load_model(write_model(tmp_path, text)), "data-model")
    assert dot.count("subgraph") == 1 and 'label="Accounts"' in dot
    assert 'id="relationship:User.team"' in dot


def test_edge_labels_are_escaped(tmp_path):
    text = write_model(tmp_path).read_text().replace('label = "reads"', 'label = "reads \\"hot\\" rows"')
    assert 'label="reads \\"hot\\" rows"' in to_dot(load_model(write_model(tmp_path, text)), "architecture")


def test_view_anchor_ids_split_by_kind(tmp_path):
    m = load_model(write_model(tmp_path))
    assert view_anchor_ids(m, "architecture") == {
        "component:api", "component:db", "interaction:api->db", "decision:d1"}
    assert view_anchor_ids(m, "data-model") == {
        "entity:User", "entity:Team", "field:User.email", "field:User.team", "relationship:User.team"}


def test_unknown_view_kind_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="view kind"):
        to_dot(load_model(write_model(tmp_path)), "sequence")


@needs_dot
def test_architecture_layout_places_cards_rows_and_edges(tmp_path):
    lay = layout(load_model(write_model(tmp_path)), "architecture")
    nodes = {n["id"]: n for n in lay["nodes"]}
    assert set(nodes) == {"component:api", "component:db"}
    api = nodes["component:api"]
    assert api["title"] == "api" and api["subtitle"] == "service"
    assert [r["id"] for r in api["rows"]] == ["decision:d1"], "a decision rides in its first affected card"
    assert api["rows"][0]["status"] == "open"
    assert all(n["w"] > 0 and n["h"] > 0 for n in nodes.values())
    assert [(e["id"], e["from"], e["to"], e["label"]) for e in lay["edges"]] == [
        ("interaction:api->db", "component:api", "component:db", "reads")]
    assert nodes["component:db"]["x"] > api["x"], "rankdir=LR puts the callee to the right"


@needs_dot
def test_data_model_layout_lists_fields_as_rows_and_starts_edges_at_them(tmp_path):
    lay = layout(load_model(write_model(tmp_path)), "data-model")
    user = next(n for n in lay["nodes"] if n["id"] == "entity:User")
    assert [(r["id"], r["label"], r["detail"]) for r in user["rows"]] == [
        ("field:User.email", "email", "str"), ("field:User.team", "team?", "str")]
    edge = lay["edges"][0]
    assert (edge["id"], edge["from_row"], edge["kind"]) == ("relationship:User.team", "field:User.team", "references")


@needs_dot
@pytest.mark.parametrize("kind", ["architecture", "data-model"])
def test_every_clickable_element_has_a_place_in_the_sample(kind):
    model = load_model(SAMPLE)
    start = time.perf_counter()
    lay = layout(model, kind)
    elapsed = time.perf_counter() - start
    assert missing_anchors(model, kind, lay) == set()
    rects = [(n["x"] - n["w"] / 2, n["y"] - n["h"] / 2, n["x"] + n["w"] / 2, n["y"] + n["h"] / 2) for n in lay["nodes"]]
    for i, a in enumerate(rects):
        for b in rects[i + 1:]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], "dot keeps cards apart"
    assert elapsed < 1.0, f"NFR-4: {kind} laid out in {elapsed:.2f}s"


@needs_dot
def test_a_seeded_missing_row_is_caught(tmp_path):
    model = load_model(write_model(tmp_path))
    lay = layout(model, "data-model")
    next(n for n in lay["nodes"] if n["id"] == "entity:User")["rows"].pop(0)
    assert missing_anchors(model, "data-model", lay) == {"field:User.email"}
    assert "field:User.email" not in layout_anchor_ids(lay)


def test_missing_dot_raises_with_the_install_command(monkeypatch):
    monkeypatch.setattr(render.shutil, "which", lambda name: None)
    with pytest.raises(RendererError, match="install"):
        run_dot("digraph { a }")


def test_too_old_dot_is_rejected(monkeypatch):
    monkeypatch.setattr(render.shutil, "which", lambda name: "/usr/bin/dot")
    monkeypatch.setattr(render, "_dot_version", lambda binary: (2, 38, 0))
    with pytest.raises(RendererError, match="2.38.*2.42.*install Graphviz: `brew install graphviz`"):
        run_dot("digraph { a }")


@needs_dot
def test_a_failing_run_raises():
    with pytest.raises(RendererError, match="dot failed"):
        run_dot("digraph { a -> }")


@needs_dot
def test_a_decision_shows_on_every_card_it_affects(tmp_path):
    from studio_delta_fixtures import write_delta
    lay = layout(load_model(write_delta(tmp_path)), "architecture")
    rows = {n["id"]: [r["id"] for r in n["rows"]] for n in lay["nodes"]}
    assert "decision:report-format" in rows["component:reporter"] and "decision:report-format" in rows["component:core"]
    assert rows["component:store"] == ["decision:storage"]


@needs_dot
def test_a_decision_on_a_field_shows_on_its_entity_card(tmp_path):
    text = write_model(tmp_path).read_text().replace('affects = ["component:api"]', 'affects = ["field:User.email"]')
    lay = layout(load_model(write_model(tmp_path, text)), "data-model")
    user = next(n for n in lay["nodes"] if n["id"] == "entity:User")
    assert [r["id"] for r in user["rows"]] == ["field:User.email", "field:User.team", "decision:d1"]


@needs_dot
def test_the_focus_scope_keeps_only_tiered_cards(tmp_path):
    from studio_delta_fixtures import write_delta
    model = load_model(write_delta(tmp_path))
    focus = layout(model, "architecture", scope="focus")
    tiers = {n["id"]: (n["tier"], n.get("change")) for n in focus["nodes"]}
    assert tiers == {
        "component:reporter": ("change", "new"), "component:core": ("change", "modify"),
        "component:cli": ("impact", None), "component:user": ("impact", None),
        "component:store": ("context", None),
    }
    assert all(e["from"] in tiers and e["to"] in tiers for e in focus["edges"])
    system = layout(model, "architecture", scope="system")
    other = next(n for n in system["nodes"] if n["id"] == "component:other")
    assert other["tier"] is None, "the system scope keeps everything, untiered where unrelated"


@needs_dot
def test_a_decision_that_affects_only_entities_still_has_a_place_in_the_architecture_view(tmp_path):
    from studio_fixtures import MINIMAL
    text = MINIMAL.replace('affects = ["component:api"]', 'affects = ["entity:User"]')
    model = load_model(write_model(tmp_path, text))
    assert missing_anchors(model, "architecture", layout(model, "architecture")) == set()
    assert missing_anchors(model, "data-model", layout(model, "data-model")) == set()


@needs_dot
def test_a_design_cards_badge_comes_from_its_decoration(tmp_path):
    """The canvas reads the one decorations map, like the Explorer and the Inspector."""
    from foundry.studio.tree import decorations
    from studio_delta_fixtures import write_delta
    model = load_model(write_delta(tmp_path))
    words = {"A": "Added", "M": "Modified", "U": "Uses", "I": "Impact"}  # the decoration words, one set of labels
    deco = decorations(model)
    for scope in ("system", "focus"):
        for n in layout(model, "architecture", scope=scope)["nodes"]:
            assert n.get("badge") == words.get(deco.get(n["id"])), (scope, n["id"])
