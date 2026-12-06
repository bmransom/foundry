"""spec-studio T3 core: the review loop over design-comments.json (design.md §Interfaces)."""

from __future__ import annotations

import json

import pytest

from foundry.studio.load import load_model
from foundry.studio.review import (
    CommentError,
    comments_path,
    load_comments,
    orphaned_ids,
    post_comment,
    reopen_comment,
    reply,
    resolve_comment,
)
from studio_fixtures import MINIMAL, write_model


@pytest.fixture
def feature(tmp_path):
    path = write_model(tmp_path)
    return path.parent, load_model(path)


def test_post_persists_a_line_stable_json_file(feature):
    feature_dir, model = feature
    c1 = post_comment(feature_dir, model, "component:db", "why a store?")
    c2 = post_comment(feature_dir, model, "field:User.email", "unique?")
    assert (c1.id, c2.id) == ("c1", "c2")
    assert c1.status == "open" and c1.target.kind == "component"
    raw = comments_path(feature_dir).read_text(encoding="utf-8")
    assert raw.endswith("}\n") and '\n  "comments": [' in raw
    data = json.loads(raw)
    assert [c["id"] for c in data["comments"]] == ["c1", "c2"]
    assert data["comments"][0]["target"] == "component:db"
    assert load_comments(feature_dir)[1].body == "unique?"


def test_ids_sort_numerically_past_nine(feature):
    feature_dir, model = feature
    for i in range(11):
        post_comment(feature_dir, model, "entity:User", f"n{i}")
    assert [c.id for c in load_comments(feature_dir)][-2:] == ["c10", "c11"]


def test_unknown_target_is_rejected_and_nothing_written(feature):
    feature_dir, model = feature
    with pytest.raises(CommentError, match="entity:Nope"):
        post_comment(feature_dir, model, "entity:Nope", "?")
    assert not comments_path(feature_dir).exists()


def test_empty_body_is_rejected(feature):
    feature_dir, model = feature
    with pytest.raises(CommentError, match="empty"):
        post_comment(feature_dir, model, "entity:User", "   ")


def test_resolve_reopen_and_reply_persist(feature):
    feature_dir, model = feature
    post_comment(feature_dir, model, "decision:d1", "which store?")
    assert resolve_comment(feature_dir, "c1").status == "resolved"
    assert load_comments(feature_dir)[0].status == "resolved"
    assert reopen_comment(feature_dir, "c1").status == "open"
    reply(feature_dir, "c1", "agent", "postgres — see the model")
    thread = load_comments(feature_dir)[0].thread
    assert [(r.author, r.body) for r in thread] == [("agent", "postgres — see the model")]
    with pytest.raises(CommentError, match="author"):
        reply(feature_dir, "c1", "robot", "hi")
    with pytest.raises(CommentError, match="c9"):
        resolve_comment(feature_dir, "c9")


def test_a_comment_whose_element_vanished_is_orphaned_not_dropped(tmp_path):
    path = write_model(tmp_path)
    post_comment(path.parent, load_model(path), "entity:Team", "rename?")
    text = MINIMAL.replace('[[entity]]\nname = "Team"\nsummary = "a team"\n', "").replace(
        '[[entity.relationship]]\nto = "Team"\nkind = "references"\nlabel = "team"\n', "")
    model = load_model(write_model(tmp_path, text))
    comments = load_comments(path.parent)
    assert [c.id for c in comments] == ["c1"]
    assert orphaned_ids(comments, model) == {"c1"}


def test_the_comments_file_is_readable_like_any_repo_file(feature):
    import os
    import stat
    feature_dir, model = feature
    post_comment(feature_dir, model, "entity:User", "?")
    mode = stat.S_IMODE(os.stat(comments_path(feature_dir)).st_mode)
    assert mode & 0o044, f"group/other cannot read it (mode {oct(mode)})"


def test_two_processes_writing_comments_lose_nothing(tmp_path):
    """The server and `foundry studio --reply` are separate processes; each read-modify-write
    of design-comments.json must see the other's (design.md Invariants)."""
    import subprocess
    import sys
    from foundry.studio.load import load_model
    from foundry.studio.review import load_comments, post_comment
    from studio_fixtures import write_model
    path = write_model(tmp_path)
    post_comment(path.parent, load_model(path), "component:api", "start")
    code = ("import sys; from foundry.studio.review import reply\n"
            "for i in range(25): reply(sys.argv[1], 'c1', sys.argv[2], f'{sys.argv[2]} {i}')")
    procs = [subprocess.Popen([sys.executable, "-c", code, str(path.parent), who]) for who in ("engineer", "agent")]
    assert all(p.wait(timeout=60) == 0 for p in procs)
    assert len(load_comments(path.parent)[0].thread) == 50


def test_an_unknown_actor_is_rejected_before_anything_is_written(tmp_path):
    """Every review action appends its event; one that cannot must not persist either."""
    from foundry.studio.events import EventLog
    from foundry.studio.load import load_model
    from foundry.studio.review import CommentError, load_comments, post_comment, resolve_comment
    from studio_fixtures import write_model
    path = write_model(tmp_path)
    with pytest.raises(CommentError, match="actor 'bot'"):
        post_comment(path.parent, load_model(path), "component:api", "hi", actor="bot")
    assert load_comments(path.parent) == [] and EventLog(path.parent).read()[0] == []
    post_comment(path.parent, load_model(path), "component:api", "hi")
    with pytest.raises(CommentError, match="actor 'bot'"):
        resolve_comment(path.parent, "c1", actor="bot")
    assert load_comments(path.parent)[0].status == "open"


def test_a_thread_records_who_opened_it(tmp_path):
    """W3C Web Annotation's creator: the root's author decides who has the last word."""
    from foundry.studio.load import load_model
    from foundry.studio.review import load_comments, post_comment, reply, resolve_comment
    from studio_fixtures import write_model
    path = write_model(tmp_path)
    post_comment(path.parent, load_model(path), "component:api", "a question from the agent", actor="agent")
    reply(path.parent, "c1", "engineer", "an answer")
    resolve_comment(path.parent, "c1")
    assert load_comments(path.parent)[0].author == "agent", "replies and status changes keep the author"


def test_only_the_engineer_or_the_agent_opens_a_thread(tmp_path):
    from foundry.studio.load import load_model
    from foundry.studio.review import CommentError, post_comment
    from studio_fixtures import write_model
    path = write_model(tmp_path)
    with pytest.raises(CommentError, match="actor 'studio'"):
        post_comment(path.parent, load_model(path), "component:api", "hi", actor="studio")
