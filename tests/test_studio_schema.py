"""spec-studio: the dataclasses are the one schema (design.md §Wire formats).

`load_model` reads `design-model.toml` through the dataclass fields; `json_schema()` emits
the same shape for editors. The committed schema file must match the generator.
"""

from __future__ import annotations

import json
from pathlib import Path

from foundry.studio.schema import SCHEMA_PATH, json_schema


def test_the_schema_mirrors_the_toml_tables():
    s = json_schema()
    assert s["additionalProperties"] is False
    assert set(s["required"]) == {"feature", "title", "summary"}
    component = s["properties"]["component"]["items"]
    assert component["additionalProperties"] is False
    assert component["properties"]["kind"]["enum"] == ["service", "module", "store", "external"]
    interaction = component["properties"]["interaction"]["items"]
    assert set(interaction["properties"]) == {"to", "label"}, "the owner comes from the parent table"
    story_id = s["properties"]["story"]["items"]["properties"]["id"]
    assert story_id["pattern"] == r"^US-\d+$"
    field = s["properties"]["entity"]["items"]["properties"]["fields"]["items"]
    assert field["properties"]["optional"] == {"type": "boolean"}
    assert field["required"] == ["name", "type"]


def test_the_committed_schema_matches_the_generator():
    committed = json.loads(Path(SCHEMA_PATH).read_text(encoding="utf-8"))
    assert committed == json_schema(), "regenerate: uv run foundry studio --schema > src/foundry/studio/design-model.schema.json"


def test_the_schema_command_prints_the_json_schema(capsys):
    """AC-4.7"""
    import json

    from foundry.cli import main
    assert main(["studio", "--schema"]) == 0
    assert json.loads(capsys.readouterr().out) == json_schema()
