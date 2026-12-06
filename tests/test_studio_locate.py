"""spec-studio US-8: go to definition (element id -> path:line) and impact with its reason."""

from __future__ import annotations

from foundry.studio.focus import impact_paths
from foundry.studio.load import load_model
from foundry.studio.locate import definitions
from studio_delta_fixtures import DELTA, SYSTEM, write_delta


FEATURE, SYSTEM_PATH = "roadmap/specs/demo/design-model.toml", "knowledge/architecture/design-model.toml"


def at(file: str, text: str, needle: str, after: str | None = None) -> str:
    """`file:line` of the first line equal to `needle` (at or after the line `after`)."""
    lines = text.splitlines()
    start = lines.index(after) if after else 0
    return f"{file}:{next(i for i, l in enumerate(lines) if i >= start and l.strip() == needle) + 1}"


def test_every_element_resolves_to_its_declaration(tmp_path):
    path = write_delta(tmp_path)
    defs = definitions(load_model(path), path, tmp_path)
    assert defs["component:reporter"] == at(FEATURE, DELTA, 'name = "reporter"')
    assert defs["interaction:reporter->store"] == at(FEATURE, DELTA, 'to = "store"', 'name = "reporter"')
    assert defs["decision:report-format"] == at(FEATURE, DELTA, 'id = "report-format"')
    assert defs["requirement:AC-1.1"] == at(FEATURE, DELTA, 'id = "AC-1.1"')
    assert defs["component:core"] == at(SYSTEM_PATH, SYSTEM, 'name = "core"')
    assert defs["field:Record.id"] == at(SYSTEM_PATH, SYSTEM, 'fields = [{ name = "id", type = "str" }]')
    assert defs["interaction:cli->core"] == at(SYSTEM_PATH, SYSTEM, 'to = "core"')


def test_an_interaction_added_by_a_touch_points_at_the_touch(tmp_path):
    delta = DELTA.replace('note = "calls the reporter"\n',
                          'note = "calls the reporter"\n[[touch.interaction]]\nto = "reporter"\nlabel = "asks"\n')
    path = write_delta(tmp_path, delta)
    defs = definitions(load_model(path), path, tmp_path)
    assert defs["interaction:core->reporter"] == at(FEATURE, delta, 'to = "reporter"')


def test_impact_carries_the_path_to_the_change(tmp_path):
    paths = impact_paths(load_model(write_delta(tmp_path)), "architecture")
    assert paths["component:cli"] == ["component:cli", "component:core"]
    assert paths["component:user"] == ["component:user", "component:cli", "component:core"]
    assert "component:store" not in paths, "context is not impact"


def test_every_toml_string_spelling_is_located(tmp_path):
    """id="d1" and name = 'api' are valid TOML; locations must not depend on the spelling."""
    from foundry.studio.punch import punch_list
    from studio_fixtures import MINIMAL, write_model
    text = MINIMAL.replace('id = "d1"', 'id="d1"').replace('name = "api"', "name = 'api'")
    path = write_model(tmp_path, text)
    model = load_model(path)
    defs = definitions(model, path, tmp_path)
    assert defs["component:api"].endswith(":" + str(text.splitlines().index("name = 'api'") + 1))
    decide = next(i for i in punch_list(model, path, tmp_path) if i.kind == "decide")
    assert decide.location == defs["decision:d1"]
