"""spec-studio US-9: every review action lands in an event log an agent listens to."""

from __future__ import annotations

import json
import os
import threading
import time

import pytest

from foundry.cli import main
from foundry.studio.events import EventLog, wait_for
from foundry.studio.load import load_model
from foundry.studio.review import load_comments, post_comment, reopen_comment, reply, resolve_comment
from studio_fixtures import write_model


@pytest.fixture
def feature(tmp_path):
    path = write_model(tmp_path)
    return path.parent, load_model(path)


def _events(feature_dir):
    return EventLog(feature_dir).read()[0]


def test_each_review_action_appends_one_event_with_its_actor(feature):
    feature_dir, model = feature
    post_comment(feature_dir, model, "component:db", "why a store?")
    reply(feature_dir, "c1", "agent", "it keeps the review durable")
    resolve_comment(feature_dir, "c1")
    reopen_comment(feature_dir, "c1", actor="agent")
    events = _events(feature_dir)
    assert [(e["event"], e["actor"], e["comment"]) for e in events] == [
        ("comment.posted", "engineer", "c1"), ("comment.replied", "agent", "c1"),
        ("comment.resolved", "engineer", "c1"), ("comment.reopened", "agent", "c1")]
    assert events[0]["target"] == "component:db" and events[0]["detail"] == {"body": "why a store?"}
    assert all(e["feature"] == "demo" and e["occurred_at"].endswith("Z") for e in events)
    log = EventLog(feature_dir).path
    assert log.relative_to(feature_dir.parents[2]).as_posix() == ".foundry/studio/demo/events.jsonl"


def test_the_log_reads_from_an_offset(feature):
    feature_dir, model = feature
    post_comment(feature_dir, model, "component:db", "one")
    post_comment(feature_dir, model, "component:api", "two")
    events, nxt = EventLog(feature_dir).read(since=1)
    assert [e["comment"] for e in events] == ["c2"] and nxt == 2


def test_listening_follows_the_heartbeat_age(feature):
    feature_dir, _ = feature
    log = EventLog(feature_dir)
    assert log.listening() is False
    log.beat()
    assert log.listening() is True
    old = time.time() - 120
    os.utime(log.heartbeat, (old, old))
    assert log.listening() is False


def test_wait_wakes_on_an_engineer_comment_not_on_the_agents_own(feature):
    feature_dir, model = feature
    post_comment(feature_dir, model, "component:db", "first")
    out = {}
    t = threading.Thread(target=lambda: out.update(r=wait_for(feature_dir, since=1, timeout=10, poll=0.05)))
    t.start()
    time.sleep(0.2)
    reply(feature_dir, "c1", "agent", "answer")  # the agent's own words do not wake it
    time.sleep(0.2)
    assert t.is_alive()
    post_comment(feature_dir, model, "component:api", "second")
    t.join(5)
    events, nxt = out["r"]
    assert [(e["event"], e["actor"]) for e in events] == [("comment.replied", "agent"), ("comment.posted", "engineer")]
    assert nxt == 3
    assert EventLog(feature_dir).listening(), "waiting beats the heartbeat"


def test_wait_times_out_empty(feature):
    feature_dir, _ = feature
    assert wait_for(feature_dir, since=0, timeout=0.2, poll=0.05) == ([], 0)


def test_the_cli_answers_as_the_agent_and_waits(feature, monkeypatch, capsys):
    feature_dir, model = feature
    monkeypatch.chdir(feature_dir.parents[2])
    post_comment(feature_dir, model, "component:db", "why?")
    assert main(["studio", "demo", "--reply", "c1", "because"]) == 0
    assert load_comments(feature_dir)[0].thread[0].author == "agent"
    capsys.readouterr()
    assert main(["studio", "demo", "--wait", "--since", "0", "--timeout", "2"]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert [json.loads(x)["event"] for x in lines[:-1]] == ["comment.posted", "comment.replied"]
    assert lines[-1] == "next 2"
    assert main(["studio", "demo", "--wait", "--timeout", "0.3"]) == 124, "nothing new: times out"


def test_a_selection_does_not_wake_the_listener_but_rides_along(feature):
    feature_dir, model = feature
    log = EventLog(feature_dir)
    out = {}
    t = threading.Thread(target=lambda: out.update(r=wait_for(feature_dir, since=0, timeout=10, poll=0.05)))
    t.start()
    time.sleep(0.2)
    log.append("selected", "engineer", target="entity:User")
    time.sleep(0.2)
    assert t.is_alive(), "a selection alone is not something to answer"
    post_comment(feature_dir, model, "entity:User", "why is this here?")
    t.join(5)
    assert [e["event"] for e in out["r"][0]] == ["selected", "comment.posted"], "the selection is the comment's context"


def test_an_event_line_is_a_studio_event(tmp_path):
    """events.jsonl lines are StudioEvent records (design.md §Public surface); an unknown
    field is a programming error, not a silent extra key."""
    from foundry.studio.events import StudioEvent
    feature_dir = tmp_path / "roadmap" / "specs" / "demo"
    feature_dir.mkdir(parents=True)
    log = EventLog(feature_dir)
    written = log.append("selected", "engineer", target="component:api")
    assert StudioEvent(**written).target == "component:api" and "comment" not in written
    with pytest.raises(TypeError):
        log.append("selected", "engineer", element="component:api")


def test_events_appended_together_land_in_one_write(tmp_path):
    """A listener reading between them must never see one without the other (Choose)."""
    feature_dir = tmp_path / "roadmap" / "specs" / "demo"
    feature_dir.mkdir(parents=True)
    log = EventLog(feature_dir)
    writes = []
    real_open = open

    def counting_open(*args, **kwargs):
        f = real_open(*args, **kwargs)
        if str(args[0]).endswith("events.jsonl") and "a" in (args[1] if len(args) > 1 else kwargs.get("mode", "")):
            write = f.write
            f.write = lambda s: (writes.append(s), write(s))[1]
        return f

    import builtins
    builtins.open = counting_open
    try:
        log.append_all([("comment.replied", "engineer", {"comment": "c1"}),
                        ("decision.chosen", "engineer", {"comment": "c1", "detail": {"option": "x"}})])
    finally:
        builtins.open = real_open
    assert len(writes) == 1 and writes[0].count("\n") == 2
    events = log.read()[0]
    assert [e["event"] for e in events] == ["comment.replied", "decision.chosen"]
    assert events[0]["occurred_at"] == events[1]["occurred_at"]


def test_a_listener_past_the_end_of_a_reset_log_starts_over(tmp_path):
    """The log is gitignored and may be deleted; an offset past its end restarts at 0."""
    import shutil
    feature_dir = tmp_path / "roadmap" / "specs" / "demo"
    feature_dir.mkdir(parents=True)
    log = EventLog(feature_dir)
    for i in range(5):
        log.append("selected", "engineer", target=f"component:c{i}")
    shutil.rmtree(log.directory)
    log.append("comment.posted", "engineer", comment="c1")
    events, nxt = wait_for(feature_dir, since=5, timeout=2, poll=0.1)
    assert [e["event"] for e in events] == ["comment.posted"] and nxt == 1


def test_a_negative_since_is_refused(tmp_path, monkeypatch, capsys):
    from foundry.cli import main
    from studio_fixtures import write_model
    write_model(tmp_path)
    monkeypatch.chdir(tmp_path)
    assert main(["studio", "demo", "--wait", "--since", "-1", "--timeout", "1"]) == 2
    assert "--since" in capsys.readouterr().out


@pytest.mark.parametrize("act", ["reply", "reopen"])
def test_wait_wakes_on_an_engineer_reply_or_reopen(feature, act):
    """AC-9.7: posting, replying, and reopening each wake a listening agent."""
    from foundry.studio.review import reopen_comment, resolve_comment
    feature_dir, model = feature
    post_comment(feature_dir, model, "component:db", "first")
    if act == "reopen":
        resolve_comment(feature_dir, "c1")
    since = EventLog(feature_dir).read(0)[1]
    reply(feature_dir, "c1", "engineer", "more") if act == "reply" else reopen_comment(feature_dir, "c1")
    start = time.monotonic()
    events, _ = wait_for(feature_dir, since=since, timeout=3, poll=0.05)
    assert time.monotonic() - start < 2, "the event woke the wait; it did not time out"
    assert [(e["event"], e["actor"]) for e in events] == [
        ("comment.replied" if act == "reply" else "comment.reopened", "engineer")]
