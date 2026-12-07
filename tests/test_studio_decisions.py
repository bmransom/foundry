"""spec-studio AC-7.8 / AC-7.9: a decision carries its question and options; the engineer
chooses in the studio, and the listening agent records the choice."""

from __future__ import annotations

import json
import threading
import urllib.request

import pytest

from foundry.studio.events import EventLog, wakes
from foundry.studio.load import load_model
from foundry.studio.model import ModelError
from foundry.studio.review import load_comments
from foundry.studio.server import make_server
from studio_fixtures import MINIMAL, write_model

DECIDED = MINIMAL.replace('''[[decision]]
id = "d1"
title = "Pick a store"
status = "open"
affects = ["component:api"]
''', '''[[decision]]
id = "d1"
title = "Pick a store"
status = "open"
affects = ["component:api"]
question = "Which store backs the API?"
context = "Reads dominate; writes are rare."
recommended = "sqlite"
[[decision.option]]
name = "sqlite"
summary = "One file, no server"
tradeoffs = "single writer"
[[decision.option]]
name = "postgres"
summary = "A server"
tradeoffs = "more to run"
''')


def test_a_decision_carries_its_question_options_and_recommendation(tmp_path):
    d = load_model(write_model(tmp_path, DECIDED)).decisions[0]
    assert d.question == "Which store backs the API?" and d.recommended == "sqlite"
    assert [(o.name, o.tradeoffs) for o in d.options] == [("sqlite", "single writer"), ("postgres", "more to run")]


@pytest.mark.parametrize("old,new,message", [
    ('recommended = "sqlite"', 'recommended = "mysql"', r"recommended 'mysql' is not one of its options"),
    ('recommended = "sqlite"', 'chosen = "mysql"', r"chosen 'mysql' is not one of its options"),
])
def test_recommended_and_chosen_name_an_option(tmp_path, old, new, message):
    with pytest.raises(ModelError, match=message):
        load_model(write_model(tmp_path, DECIDED.replace(old, new)))


def _post(url, payload):
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        with e:
            return e.code, json.loads(e.read())


def test_choosing_posts_the_choice_and_wakes_the_agent(tmp_path):
    path = write_model(tmp_path, DECIDED)
    httpd = make_server(tmp_path, "demo", port=0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    try:
        assert _post(base + "/api/decisions/d1/choose", {"option": "mysql"})[0] == 400
        assert _post(base + "/api/decisions/nope/choose", {"option": "sqlite"})[0] == 400
        status, comment = _post(base + "/api/decisions/d1/choose", {"option": "postgres"})
        assert status == 201 and comment["target"] == "decision:d1"
        assert load_comments(path.parent)[0].body == "Chose postgres: A server"
        status, _ = _post(base + "/api/decisions/d1/choose", {"option": "sqlite"})  # changing your mind replies in the same thread
        assert status == 201 and load_comments(path.parent)[0].thread[-1].body == "Chose sqlite: One file, no server"
        chosen = [e for e in EventLog(path.parent).read()[0] if e["event"] == "decision.chosen"]
        assert [(e["actor"], e["target"], e["detail"]["option"]) for e in chosen] == [
            ("engineer", "decision:d1", "postgres"), ("engineer", "decision:d1", "sqlite")]
        assert all(wakes(e) for e in chosen), "a choice wakes the listening agent"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_choosing_writes_its_comment_event_and_decision_chosen_together(tmp_path):
    path = write_model(tmp_path, DECIDED)
    httpd = make_server(tmp_path, "demo", port=0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        _post(f"http://127.0.0.1:{httpd.server_address[1]}/api/decisions/d1/choose", {"option": "sqlite"})
    finally:
        httpd.shutdown()
        httpd.server_close()
    events = [e for e in EventLog(path.parent).read()[0] if e["actor"] == "engineer"]
    assert [e["event"] for e in events[-2:]] == ["comment.posted", "decision.chosen"]
    assert events[-1]["comment"] == events[-2]["comment"] and events[-1]["occurred_at"] == events[-2]["occurred_at"]


def test_option_names_are_unique_within_a_decision(tmp_path):
    """recommended, chosen, and Choose all find an option by name."""
    text = DECIDED.replace('name = "postgres"', 'name = "sqlite"').replace('recommended = "sqlite"\n', "")
    with pytest.raises(ModelError, match=r"option 'sqlite' appears twice"):
        load_model(write_model(tmp_path, text))


def test_a_decision_id_the_page_must_encode_can_be_chosen(tmp_path):
    path = write_model(tmp_path, DECIDED.replace('id = "d1"', 'id = "store@v2"'))
    httpd = make_server(tmp_path, "demo", port=0)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    try:
        status, _ = _post(f"http://127.0.0.1:{httpd.server_address[1]}/api/decisions/store%40v2/choose", {"option": "sqlite"})
    finally:
        httpd.shutdown()
        httpd.server_close()
    assert status == 201
