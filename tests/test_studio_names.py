"""spec-studio AC-7.7: obscure names in a feature's model land on the punch list."""

from __future__ import annotations

import pytest

from foundry.studio.load import load_model
from foundry.studio.names import obscure_words
from foundry.studio.punch import punch_list
from studio_delta_fixtures import DELTA, write_delta


@pytest.mark.parametrize("name,flags", [
    ("ts", [("ts", "timestamp")]),
    ("cfg_path", [("cfg", "config")]),
    ("RequestCtx", [("ctx", "context")]),
    ("xyz", [("xyz", None)]),
    ("occurred_at", []),
    ("StudioEvent", []),
    ("design-model.toml", []),
    ("id", []), ("url", []), ("api", []),
    ("link-by-id", []), ("try_again", []),  # a final y is a vowel: by, my, try
])
def test_names_are_split_into_words_and_each_is_judged(name, flags):
    assert obscure_words(name) == flags


def test_a_glossary_term_is_never_flagged():
    assert obscure_words("ts_ledger", allowed={"ts"}) == []


def test_an_obscure_name_the_feature_defines_is_a_rename_item(tmp_path):
    delta = DELTA.replace('name = "reporter"', 'name = "rpt-mgr"').replace(
        'affects = ["component:reporter", "component:core"]', 'affects = ["component:rpt-mgr", "component:core"]').replace(
        'touches = ["component:reporter", "component:core"]', 'touches = ["component:rpt-mgr", "component:core"]')
    path = write_delta(tmp_path, delta)
    items = [i for i in punch_list(load_model(path), path, tmp_path) if i.kind == "rename"]
    assert [(i.target, i.reason) for i in items] == [
        ("component:rpt-mgr", "'rpt' is not a word; spell it out"),
        ("component:rpt-mgr", "'mgr' abbreviates 'manager'; spell it out"),
    ]
    assert items[0].location.startswith("roadmap/specs/demo/design-model.toml:")


def test_system_names_are_not_the_features_to_fix(tmp_path):
    system_obscure = DELTA  # the base defines 'cli' (allowlisted) and nothing obscure; the delta adds nothing obscure
    path = write_delta(tmp_path, system_obscure)
    assert not [i for i in punch_list(load_model(path), path, tmp_path) if i.kind == "rename"]
