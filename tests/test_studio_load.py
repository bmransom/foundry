"""spec-studio T1: the design model structs + load_model / anchor_ids (design.md §Public surface)."""

from __future__ import annotations

import pytest

from foundry.studio.generate import drift, generate_specs
from foundry.studio.load import anchor_ids, load_model
from foundry.studio.model import ModelError, TargetRef
from studio_fixtures import MINIMAL, SAMPLE, write_model


def test_minimal_model_loads_with_owners_from_parent_tables(tmp_path):
    m = load_model(write_model(tmp_path))
    assert m.feature == "demo"
    api = next(c for c in m.components if c.name == "api")
    assert api.interactions[0].from_component == "api"
    assert api.interactions[0].to_component == "db"
    user = next(e for e in m.entities if e.name == "User")
    assert [f.name for f in user.fields] == ["email", "team"]
    assert user.fields[1].optional is True and user.fields[0].optional is False
    assert user.relationships[0].from_entity == "User"
    assert user.relationships[0].to_entity == "Team"


def test_anchor_ids_names_every_element(tmp_path):
    m = load_model(write_model(tmp_path))
    assert anchor_ids(m) == {
        "story:US-1", "requirement:AC-1.1", "requirement:NFR-1",
        "component:api", "component:db", "interaction:api->db", "decision:d1",
        "entity:User", "entity:Team", "field:User.email", "field:User.team",
        "relationship:User.team",
    }


def test_target_ref_round_trips_through_its_element_id():
    t = TargetRef.parse("interaction:api->db")
    assert (t.kind, t.ref) == ("interaction", "api->db")
    assert str(t) == "interaction:api->db"
    with pytest.raises(ModelError):
        TargetRef.parse("nokind")
    with pytest.raises(ModelError):
        TargetRef.parse("planet:Mars")


# Each seeded defect: (old text, new text, the error it must name). design.md rules, one each.
DEFECTS = {
    "unknown key": ('name = "api"\n', 'name = "api"\ncolour = "red"\n', r"unknown key 'colour'"),
    "missing required key": ('name = "Team"\nsummary = "a team"\n', 'name = "Team"\n', r"missing required key 'summary'"),
    "whitespace name": ('id = "d1"', 'id = "d 1"', r"whitespace"),
    "empty name": ('id = "d1"', 'id = ""', r"empty"),
    "duplicate name": ('name = "Team"', 'name = "User"', r"duplicate entity 'User'"),
    "dangling interaction": ('to = "db"', 'to = "nope"', r"unknown component 'nope'"),
    "dangling relationship": ('to = "Team"', 'to = "Nobody"', r"unknown entity 'Nobody'"),
    "dangling affects": ('affects = ["component:api"]', 'affects = ["component:ghost"]', r"affects unknown element 'component:ghost'"),
    "dangling story": ('story = "US-1"', 'story = "US-9"', r"unknown story 'US-9'"),
    "bad enum": ('kind = "store"', 'kind = "database"', r"'database'.*service"),
    "functional with category": ('story = "US-1"\n', 'story = "US-1"\ncategory = "cost"\n', r"functional .*category"),
    "nfr without category": ('category = "performance"\n', "", r"non-functional .*category"),
    "story id pattern": ('id = "US-1"\ntitle', 'id = "Story-1"\ntitle', r"US-<n>"),
    "non-EARS": ("WHEN x happens, THE tool SHALL do y.", "The tool does y.", r"EARS"),
    "be able to": ("WHEN x happens, THE tool SHALL do y.", "THE engineer SHALL be able to do y.", r"be able to"),
    "feature mismatch": ('feature = "demo"', 'feature = "other"', r"directory 'demo'"),
    "bad type": ('{ name = "team", type = "str", optional = true }', '{ name = "team", type = "str", optional = "yes" }', r"optional.*bool"),
    "duplicate interaction pair": ('label = "reads"\n', 'label = "reads"\n[[component.interaction]]\nto = "db"\nlabel = "writes"\n', r"duplicate interaction 'api->db'"),
    "toml syntax": ('title = "Demo"', 'title = Demo', r"TOML"),
}


@pytest.mark.parametrize("name", sorted(DEFECTS))
def test_each_seeded_defect_raises_model_error(tmp_path, name):
    old, new, message = DEFECTS[name]
    assert old in MINIMAL, f"seed for '{name}' no longer matches the fixture"
    path = write_model(tmp_path, MINIMAL.replace(old, new, 1))
    with pytest.raises(ModelError, match=message) as exc:
        load_model(path)
    assert str(path) in str(exc.value), "a ModelError names the file"


def test_element_id_collision_is_rejected(tmp_path):
    collide = MINIMAL + '''
[[entity]]
name = "A"
summary = "s"
fields = [{ name = "b.c", type = "str" }]

[[entity]]
name = "A.b"
summary = "s"
fields = [{ name = "c", type = "str" }]
'''
    with pytest.raises(ModelError, match=r"element id 'field:A\.b\.c'"):
        load_model(write_model(tmp_path, collide))


def test_every_problem_is_reported_at_once(tmp_path):
    text = MINIMAL.replace('to = "db"', 'to = "nope"').replace('kind = "store"', 'kind = "database"')
    with pytest.raises(ModelError) as exc:
        load_model(write_model(tmp_path, text))
    assert "nope" in str(exc.value) and "database" in str(exc.value)


def test_the_dog_food_sample_loads():
    m = load_model(SAMPLE)
    assert m.feature == "spec-studio"
    assert len(m.stories) >= 5 and len(m.entities) >= 15
    assert "field:DesignModel.entities" in anchor_ids(m)


def test_the_dog_food_spec_is_generated_from_the_model_and_current():
    """The spec's requirement lists and diagrams are generated blocks (AC-4.3), and none
    has drifted from design-model.toml (AC-4.4): edit the model, then --generate."""
    spec_dir = SAMPLE.parent
    for name in ("functional-requirements", "non-functional-requirements"):
        assert f"<!-- generated:{name} " in (spec_dir / "requirements.md").read_text(encoding="utf-8")
    assert drift(generate_specs(load_model(SAMPLE)), spec_dir) == []


def test_the_wire_format_example_in_the_design_loads(tmp_path):
    """design.md's TOML example is copied by builders; it must load as written."""
    import re
    design = (SAMPLE.parent / "design.md").read_text(encoding="utf-8")
    example = re.search(r"\*\*Wire formats\*\*.*?```toml\n(.*?)```", design, re.S).group(1)
    model = load_model(write_model(tmp_path, example, feature="spec-studio"))
    assert model.components and model.entities and model.decisions


def test_a_functional_criterion_id_is_ac_story_dot_n(tmp_path):
    """Only AC-<n>.<m> can be a Scenario tag, so only it can ever be checked (AC-7.2)."""
    with pytest.raises(ModelError, match=r"'R1' .*AC-<n>\.<m>"):
        load_model(write_model(tmp_path, MINIMAL.replace('id = "AC-1.1"', 'id = "R1"')))


def test_an_empty_feature_name_is_rejected(tmp_path):
    with pytest.raises(ModelError, match=r"feature '' differs from its directory 'demo'"):
        load_model(write_model(tmp_path, MINIMAL.replace('feature = "demo"', 'feature = ""')))
