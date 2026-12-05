"""spec-studio T2: to_dot + render_svg for both views (design.md §Interfaces, §Metrics)."""

from __future__ import annotations

import os
import shutil
import time
import xml.etree.ElementTree as ET

import pytest

from foundry.studio import render
from foundry.studio.load import load_model
from foundry.studio.render import RendererError, missing_anchors, render_svg, to_dot, view_anchor_ids
from studio_fixtures import SAMPLE, write_model

# Local runs without Graphviz skip; CI (which installs it) must never skip.
needs_dot = pytest.mark.skipif(
    shutil.which("dot") is None and not os.environ.get("CI"),
    reason="Graphviz dot not installed (CI installs it)",
)


def test_architecture_dot_carries_components_interactions_and_decisions(tmp_path):
    dot = to_dot(load_model(write_model(tmp_path)), "architecture")
    for element_id in ("component:api", "component:db", "interaction:api->db", "decision:d1"):
        assert f'id="{element_id}"' in dot
    assert "reads" in dot and "Pick a store" in dot
    assert "cylinder" in dot, "a store renders as a cylinder"


def test_data_model_dot_shows_field_names_with_ids_and_tooltips(tmp_path):
    dot = to_dot(load_model(write_model(tmp_path)), "data-model")
    for element_id in ("entity:User", "entity:Team", "relationship:User.team"):
        assert f'id="{element_id}"' in dot
    assert 'ID="field:User.email"' in dot and 'TOOLTIP="email: str"' in dot
    assert "team?" in dot, "an optional field is marked"


def test_view_anchor_ids_split_by_kind(tmp_path):
    m = load_model(write_model(tmp_path))
    assert view_anchor_ids(m, "architecture") == {
        "component:api", "component:db", "interaction:api->db", "decision:d1"}
    assert view_anchor_ids(m, "data-model") == {
        "entity:User", "entity:Team", "field:User.email", "field:User.team",
        "relationship:User.team"}


def test_unknown_view_kind_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="view kind"):
        to_dot(load_model(write_model(tmp_path)), "sequence")


def test_labels_and_tooltips_are_escaped(tmp_path):
    text = write_model(tmp_path).read_text().replace(
        '{ name = "email", type = "str" }', '{ name = "email", type = "Map<str, \\"x\\"> & y" }').replace(
        'title = "Pick a store"', 'title = "Pick \\"a\\" store"')
    model = load_model(write_model(tmp_path, text))
    assert "Map&lt;str, &quot;x&quot;&gt; &amp; y" in to_dot(model, "data-model")
    assert 'tooltip="open: Pick \\"a\\" store"' in to_dot(model, "architecture")


@needs_dot
@pytest.mark.parametrize("kind", ["architecture", "data-model"])
def test_every_clickable_element_is_an_svg_id_in_the_sample(kind):
    model = load_model(SAMPLE)
    start = time.perf_counter()
    svg = render_svg(to_dot(model, kind))
    elapsed = time.perf_counter() - start
    assert svg.lstrip().startswith("<svg"), "render_svg returns an embeddable <svg> element"
    assert missing_anchors(model, kind, svg) == set()
    assert 'id="a_field:' not in svg, "a field cell's a_ prefix is stripped"
    ids = [el.get("id") for el in ET.fromstring(svg).iter() if el.get("id")]
    assert len(ids) == len(set(ids)), "no SVG id repeats"
    assert elapsed < 1.0, f"NFR-4: {kind} rendered in {elapsed:.2f}s"


@needs_dot
def test_a_seeded_missing_field_id_is_caught(tmp_path):
    model = load_model(write_model(tmp_path))
    dot = to_dot(model, "data-model").replace('ID="field:User.email" ', "", 1)
    assert missing_anchors(model, "data-model", render_svg(dot)) == {"field:User.email"}


def test_missing_dot_raises_with_the_install_command(monkeypatch):
    monkeypatch.setattr(render.shutil, "which", lambda name: None)
    with pytest.raises(RendererError, match="install"):
        render_svg("digraph { a }")


def test_too_old_dot_is_rejected(monkeypatch):
    monkeypatch.setattr(render.shutil, "which", lambda name: "/usr/bin/dot")
    monkeypatch.setattr(render, "_dot_version", lambda binary: (2, 38, 0))
    with pytest.raises(RendererError, match="2.38.*2.42"):
        render_svg("digraph { a }")


@needs_dot
def test_a_failing_render_raises():
    with pytest.raises(RendererError, match="dot failed"):
        render_svg("digraph { a -> }")


def test_entities_group_into_their_context(tmp_path):
    text = write_model(tmp_path).read_text().replace(
        '[[entity]]\nname = "User"\n', '[[entity]]\nname = "User"\ncontext = "Accounts"\n').replace(
        '[[entity]]\nname = "Team"\n', '[[entity]]\nname = "Team"\ncontext = "Accounts"\n')
    dot = to_dot(load_model(write_model(tmp_path, text)), "data-model")
    assert dot.count("subgraph") == 1 and 'label="Accounts"' in dot
    cluster = dot[dot.index("subgraph"):dot.index("}", dot.index("subgraph"))]
    assert 'id="entity:User"' in cluster and 'id="entity:Team"' in cluster


def test_a_decision_marker_shares_its_component_column(tmp_path):
    dot = to_dot(load_model(write_model(tmp_path)), "architecture")
    assert '{ rank=same; "decision:d1"; "api" }' in dot
    assert 'label="d1"' in dot, "the marker is labelled with the decision id, not its title"


def test_decision_state_is_carried_by_form(tmp_path):
    base = write_model(tmp_path).read_text()
    open_dot = to_dot(load_model(write_model(tmp_path, base)), "architecture")
    assert 'style="rounded,dashed,filled"' in open_dot
    gone = base.replace('status = "open"', 'status = "superseded"')
    assert "<S>d1</S>" in to_dot(load_model(write_model(tmp_path, gone)), "architecture")


@needs_dot
def test_a_field_type_cell_maps_back_to_its_field(tmp_path):
    from foundry.studio.render import TYPE_CELL
    svg = render_svg(to_dot(load_model(write_model(tmp_path)), "data-model"))
    ids = {el.get("id") for el in ET.fromstring(svg).iter() if el.get("id")}
    assert {"field:User.email", f"field:User.email{TYPE_CELL}"} <= ids
