"""spec-studio: each view as a directed graph (design.md §Public surface `Graph`).

The graph is the one topology the layout, the anchor checks, the cycle rules, and (later)
spec generation read. A cycle is a property to check, not a type to impose: ownership
edges may not loop (except a type that contains itself); every other edge may.
"""

from __future__ import annotations

import pytest

from foundry.studio.graph import build_order, strongly_connected, to_graph
from foundry.studio.load import load_model
from foundry.studio.model import ModelError
from studio_fixtures import MINIMAL, SAMPLE, write_model


def test_architecture_graph_has_a_node_per_component_and_an_edge_per_interaction(tmp_path):
    g = to_graph(load_model(write_model(tmp_path)), "architecture")
    assert [(n.id, n.label, n.kind) for n in g.nodes] == [
        ("component:api", "api", "service"), ("component:db", "db", "store")]
    assert [(e.id, e.source, e.target, e.kind) for e in g.edges] == [
        ("interaction:api->db", "component:api", "component:db", "interaction")]
    assert g.successors("component:api") == ("component:db",)


def test_data_model_graph_keeps_relationship_kind_and_source_row(tmp_path):
    g = to_graph(load_model(write_model(tmp_path)), "data-model")
    (edge,) = g.edges
    assert (edge.source, edge.target, edge.kind, edge.source_row) == (
        "entity:User", "entity:Team", "references", "field:User.team")


def test_the_sample_architecture_builds_in_waves():
    g = to_graph(load_model(SAMPLE), "architecture")
    waves = build_order(g)
    wave_of = {n: i for i, w in enumerate(waves) for n in w}
    assert sum(len(w) for w in waves) == len(g.nodes)
    cyclic = {n for group in strongly_connected(g) if len(group) > 1 for n in group}
    for e in g.edges:  # a dependency builds first, unless both ends share a cycle (one wave)
        if e.source in cyclic and e.target in cyclic and wave_of[e.source] == wave_of[e.target]:
            continue
        assert wave_of[e.target] < wave_of[e.source], e.id
    leaves = {n.id for n in g.nodes if not any(e.source == n.id for e in g.edges)}
    assert "component:dot" in leaves and set(waves[0]) == leaves, "leaves build first"
    assert waves[-1] == ["component:engineer"]


def test_the_sample_data_model_cycles_through_references_only():
    g = to_graph(load_model(SAMPLE), "data-model")
    groups = {frozenset(s) for s in strongly_connected(g) if len(s) > 1}
    assert frozenset({"entity:Component", "entity:Interaction"}) in groups
    owned = to_graph(load_model(SAMPLE), "data-model", kinds=("has-one", "has-many"))
    assert all(len(s) == 1 for s in strongly_connected(owned)), "ownership never loops"
    waves = build_order(g)  # a cycle collapses into one wave instead of failing
    assert any({"entity:Component", "entity:Interaction"} <= set(w) for w in waves)


def test_a_type_that_contains_itself_is_allowed(tmp_path):
    text = MINIMAL + '''
[[entity]]
name = "Node"
summary = "a tree"
fields = [{ name = "children", type = "list[Node]" }]
[[entity.relationship]]
to = "Node"
kind = "has-many"
label = "children"
'''
    load_model(write_model(tmp_path, text))


def test_an_ownership_cycle_is_a_model_error(tmp_path):
    text = MINIMAL.replace('to = "Team"\nkind = "references"', 'to = "Team"\nkind = "has-many"') + '''
[[entity.relationship]]
to = "User"
kind = "has-one"
label = "owner"
'''
    # the appended relationship belongs to Team (the last [[entity]] in MINIMAL)
    with pytest.raises(ModelError, match=r"ownership cycle: entity:(Team|User) -> entity:(User|Team)"):
        load_model(write_model(tmp_path, text))
