"""Runner for features/studio.feature: drives `foundry studio` over real HTTP."""

from __future__ import annotations

import json
import os
import shutil
import threading
import urllib.error
import urllib.request

import pytest

from foundry.studio.load import load_model
from foundry.studio.render import layout_anchor_ids, view_anchor_ids
from foundry.studio.review import comments_path, post_comment
from foundry.studio.server import make_server
from studio_fixtures import MINIMAL, copy_sample, write_model

needs_dot = pytest.mark.skipif(
    shutil.which("dot") is None and not os.environ.get("CI"),
    reason="Graphviz dot not installed (CI installs it)",
)


@pytest.fixture
def studio():
    servers = []

    def start(repo_root, feature):
        httpd = make_server(repo_root, feature, port=0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        servers.append(httpd)
        return f"http://127.0.0.1:{httpd.server_address[1]}"

    yield start
    for httpd in servers:
        httpd.shutdown()
        httpd.server_close()


def _get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return r.status, r.read().decode("utf-8")


def _post(url, payload=None):
    data = json.dumps(payload or {}).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        with e:
            return e.code, json.loads(e.read())


def _tree_ids(items):
    out = set()
    for it in items:
        out.add(it["id"])
        out |= _tree_ids(it["children"])
    return out


@needs_dot
def test_scenario_review_state_carries_both_views_and_every_anchor(tmp_path, studio):
    model_path = copy_sample(tmp_path)
    base = studio(tmp_path, "spec-studio")
    status, page = _get(base + "/")
    assert status == 200 and "<title>" in page
    state = json.loads(_get(base + "/api/state")[1])
    assert state["error"] is None
    model = load_model(model_path)
    for kind in ("architecture", "data-model"):
        assert view_anchor_ids(model, kind) <= layout_anchor_ids(state["views"][kind])
    wanted = {f"story:{s.id}" for s in model.stories} | {f"requirement:{r.id}" for r in model.requirements} \
        | {f"decision:{d.id}" for d in model.decisions}
    assert "toc" not in state, "the Explorer tree replaced toc"
    assert wanted <= _tree_ids(state["explorer"]["system"])


@needs_dot
def test_scenario_a_comment_persists_then_resolves(tmp_path, studio):
    model_path = copy_sample(tmp_path)
    base = studio(tmp_path, "spec-studio")
    status, comment = _post(base + "/api/comments",
                            {"target": "component:design-comments.json", "body": "why a store?"})
    assert status == 201 and comment["id"] == "c1"
    stored = json.loads(comments_path(model_path.parent).read_text())["comments"]
    assert stored[0]["target"] == "component:design-comments.json" and stored[0]["status"] == "open"
    assert _post(base + "/api/comments/c1/resolve")[0] == 200
    stored = json.loads(comments_path(model_path.parent).read_text())["comments"]
    assert stored[0]["status"] == "resolved"


def test_scenario_a_comment_on_an_unknown_element_is_rejected(tmp_path, studio):
    model_path = copy_sample(tmp_path)
    base = studio(tmp_path, "spec-studio")
    status, body = _post(base + "/api/comments", {"target": "entity:Nope", "body": "?"})
    assert status == 400 and "entity:Nope" in body["error"]
    assert not comments_path(model_path.parent).exists()


def test_scenario_a_broken_model_shows_its_error(tmp_path, studio):
    path = write_model(tmp_path, MINIMAL.replace('to = "db"', 'to = "nope"'))
    base = studio(tmp_path, "demo")
    state = json.loads(_get(base + "/api/state")[1])
    assert str(path) in state["error"] and "nope" in state["error"]
    assert state["views"] == {}


@needs_dot
def test_scenario_an_orphaned_comment_is_listed_not_dropped(tmp_path, studio):
    path = write_model(tmp_path)
    post_comment(path.parent, load_model(path), "entity:Team", "rename?")
    write_model(tmp_path, MINIMAL.replace('[[entity]]\nname = "Team"\nsummary = "a team"\n', "").replace(
        '[[entity.relationship]]\nto = "Team"\nkind = "references"\nlabel = "team"\n', ""))
    base = studio(tmp_path, "demo")
    state = json.loads(_get(base + "/api/state")[1])
    assert [(c["id"], c["orphaned"]) for c in state["comments"]] == [("c1", True)]


def test_version_changes_when_the_model_changes(tmp_path, studio):
    path = write_model(tmp_path)
    base = studio(tmp_path, "demo")
    v1 = json.loads(_get(base + "/api/version")[1])["version"]
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 1_000_000))
    v2 = json.loads(_get(base + "/api/version")[1])["version"]
    assert v1 != v2



@needs_dot
def test_the_state_carries_focus_views_and_the_punch_list(tmp_path, studio):
    from studio_delta_fixtures import write_delta
    write_delta(tmp_path)
    base = studio(tmp_path, "demo")
    state = json.loads(_get(base + "/api/state")[1])
    assert state["error"] is None and state["has_focus"] is True
    focus = {n["id"]: n["tier"] for n in state["focus_views"]["architecture"]["nodes"]}
    assert focus["component:reporter"] == "change" and "component:other" not in focus
    assert [i["kind"] for i in state["punch"]] == ["decide", "check", "check"]
    assert state["punch"][0]["location"].startswith("roadmap/specs/demo/design-model.toml:")


def test_editing_the_system_model_or_a_scenario_changes_the_version(tmp_path, studio):
    from studio_delta_fixtures import write_delta
    write_delta(tmp_path)
    base = studio(tmp_path, "demo")
    v1 = json.loads(_get(base + "/api/version")[1])["version"]
    system = tmp_path / "knowledge" / "architecture" / "design-model.toml"
    os.utime(system, ns=(system.stat().st_atime_ns, system.stat().st_mtime_ns + 1_000_000))
    v2 = json.loads(_get(base + "/api/version")[1])["version"]
    (tmp_path / "features").mkdir()
    (tmp_path / "features" / "demo.feature").write_text("Feature: x\n  @AC-1.2\n  Scenario: y\n")
    v3 = json.loads(_get(base + "/api/version")[1])["version"]
    assert len({v1, v2, v3}) == 3


@needs_dot
def test_the_state_carries_definitions_and_impact_paths(tmp_path, studio):
    from studio_delta_fixtures import write_delta
    write_delta(tmp_path)
    base = studio(tmp_path, "demo")
    state = json.loads(_get(base + "/api/state")[1])
    assert state["definitions"]["component:reporter"].startswith("roadmap/specs/demo/design-model.toml:")
    assert state["definitions"]["component:core"].startswith("knowledge/architecture/design-model.toml:")
    assert state["impact_paths"]["architecture"]["component:user"] == ["component:user", "component:cli", "component:core"]
    assert state["files"] == {"model": "roadmap/specs/demo/design-model.toml",
                              "base": "knowledge/architecture/design-model.toml", "folded": []}


def test_source_serves_only_the_model_and_its_base(tmp_path, studio):
    from studio_delta_fixtures import DELTA, write_delta
    write_delta(tmp_path)
    (tmp_path / "secret.txt").write_text("no")
    base = studio(tmp_path, "demo")
    status, body = _get(base + "/api/source?path=roadmap/specs/demo/design-model.toml")
    assert status == 200 and json.loads(body)["text"] == DELTA
    for bad in ("secret.txt", "roadmap/specs/demo/../../../secret.txt", "/etc/hosts"):
        try:
            urllib.request.urlopen(base + "/api/source?path=" + bad, timeout=5)
            raise AssertionError(f"served {bad}")
        except urllib.error.HTTPError as e:
            with e:
                assert e.code == 404


def test_the_page_logs_selections_and_the_studio_logs_reloads(tmp_path, studio):
    from foundry.studio.events import EventLog
    path = write_model(tmp_path)
    base = studio(tmp_path, "demo")
    json.loads(_get(base + "/api/state")[1])
    assert _post(base + "/api/events", {"event": "selected", "target": "entity:User"})[0] == 201
    assert _post(base + "/api/events", {"event": "selected", "target": "entity:Nope"})[0] == 400
    assert _post(base + "/api/events", {"event": "deleted", "target": "entity:User"})[0] == 400
    events = EventLog(path.parent).read()[0]
    kinds = [(e["event"], e["actor"]) for e in events]
    assert ("model.reloaded", "studio") in kinds and ("problems.changed", "studio") in kinds
    assert ("selected", "engineer") in kinds
    served = json.loads(_get(base + "/api/events?since=0")[1])
    assert served["next"] == len(events) and served["events"][-1]["event"] == "selected"


def test_version_carries_the_agents_presence(tmp_path, studio):
    from foundry.studio.events import EventLog
    path = write_model(tmp_path)
    base = studio(tmp_path, "demo")
    assert json.loads(_get(base + "/api/version")[1])["agent"]["listening"] is False
    EventLog(path.parent).beat()
    assert json.loads(_get(base + "/api/version")[1])["agent"]["listening"] is True


def test_problems_changed_counts_every_punch_kind(tmp_path, studio):
    from foundry.studio.events import EventLog
    from foundry.studio.punch import GROUPS
    path = write_model(tmp_path)
    base = studio(tmp_path, "demo")
    json.loads(_get(base + "/api/state")[1])
    changed = [e for e in EventLog(path.parent).read()[0] if e["event"] == "problems.changed"]
    assert set(changed[-1]["detail"]) == {"total", *(kind for kind, _ in GROUPS)}


@needs_dot
def test_a_comment_round_trips_in_under_300_ms(tmp_path, studio):
    """NFR-4 / the Comment round-trip metric: post, persist, and the refreshed state that
    carries it, at the dog-food model's size."""
    import time
    copy_sample(tmp_path)
    base = studio(tmp_path, "spec-studio")
    json.loads(_get(base + "/api/state")[1])  # the first state lays out; later ones reuse it
    start = time.perf_counter()
    status, comment = _post(base + "/api/comments", {"target": "component:renderer", "body": "timed"})
    state = json.loads(_get(base + "/api/state")[1])
    elapsed = time.perf_counter() - start
    assert status == 201 and any(c["id"] == comment["id"] for c in state["comments"])
    assert elapsed < 0.3, f"comment round-trip took {elapsed * 1000:.0f} ms"


def test_the_views_are_regenerated_from_the_model(tmp_path, studio):
    """AC-1.2: change the model, and the served view changes with it; nothing is drawn by hand."""
    path = write_model(tmp_path)
    base = studio(tmp_path, "demo")
    ids = lambda: {n["id"] for n in json.loads(_get(base + "/api/state")[1])["views"]["architecture"]["nodes"]}
    assert "component:cache" not in ids()
    path.write_text(MINIMAL.replace('[[component]]\nname = "db"', '[[component]]\nname = "cache"\nkind = "store"\nsummary = "a cache"\n\n[[component]]\nname = "db"'), encoding="utf-8")
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 1_000_000))
    assert "component:cache" in ids()


def test_both_requirement_kinds_are_served_and_commentable(tmp_path, studio):
    """AC-5.1"""
    write_model(tmp_path)
    base = studio(tmp_path, "demo")
    state = json.loads(_get(base + "/api/state")[1])
    assert {r["kind"] for r in state["requirements"]} == {"functional", "non-functional"}
    for target in ("requirement:AC-1.1", "requirement:NFR-1"):
        assert _post(base + "/api/comments", {"target": target, "body": "why?"})[0] == 201


def test_the_version_changes_when_any_input_of_the_state_changes(tmp_path, studio):
    """A spec file decides drift and the glossary decides names; editing either must
    refresh the page (design.md Invariants)."""
    path = write_model(tmp_path)
    (path.parent / "requirements.md").write_text("# demo\n", encoding="utf-8")
    glossary = tmp_path / "knowledge" / "glossary.md"
    glossary.parent.mkdir(parents=True, exist_ok=True)
    glossary.write_text("| Term |\n|---|\n| **api** |\n", encoding="utf-8")
    base = studio(tmp_path, "demo")
    version = lambda: json.loads(_get(base + "/api/version")[1])["version"]
    for edited in (path.parent / "requirements.md", glossary):
        before = version()
        os.utime(edited, ns=(edited.stat().st_atime_ns, edited.stat().st_mtime_ns + 1_000_000))
        assert version() != before, edited.name


def test_reloads_and_count_changes_are_logged_each_time_and_only_then(tmp_path, studio):
    """AC-9.2, AC-9.6: the triggers, not just the first emission."""
    from foundry.studio.events import EventLog
    path = write_model(tmp_path)
    base = studio(tmp_path, "demo")
    kinds = lambda: [e["event"] for e in EventLog(path.parent).read()[0] if e["actor"] == "studio"]
    _get(base + "/api/state")
    first = kinds()
    _get(base + "/api/state")
    assert kinds() == first, "an unchanged state logs nothing"
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 1_000_000))
    _get(base + "/api/state")
    assert kinds().count("model.reloaded") == first.count("model.reloaded") + 1
    _post(base + "/api/comments", {"target": "component:api", "body": "why?"})
    _get(base + "/api/state")
    changed = [e for e in EventLog(path.parent).read()[0] if e["event"] == "problems.changed"]
    assert len(changed) >= 2 and changed[-1]["detail"]["resolve"] == 1


def test_a_bad_since_is_a_400(tmp_path, studio):
    write_model(tmp_path)
    base = studio(tmp_path, "demo")
    try:
        urllib.request.urlopen(base + "/api/events?since=abc", timeout=10)
        status = 200
    except urllib.error.HTTPError as e:
        with e:
            status = e.code
    assert status == 400


def test_a_literal_string_base_is_tracked_like_any_other(tmp_path, studio):
    """TOML allows base = '...'; the source view, the version, and the views all follow it."""
    from studio_delta_fixtures import DELTA, SYSTEM, write_delta
    path = write_delta(tmp_path, DELTA.replace('base = "../../../knowledge/architecture/design-model.toml"',
                                               "base = '../../../knowledge/architecture/design-model.toml'"))
    base = studio(tmp_path, "demo")
    assert _get(base + "/api/source?path=knowledge/architecture/design-model.toml")[0] == 200
    system = tmp_path / "knowledge" / "architecture" / "design-model.toml"
    v1 = json.loads(_get(base + "/api/version")[1])["version"]
    system.write_text(SYSTEM + '\n[[component]]\nname = "cache"\nkind = "store"\nsummary = "a cache"\n', encoding="utf-8")
    os.utime(system, ns=(system.stat().st_atime_ns, system.stat().st_mtime_ns + 1_000_000))
    assert json.loads(_get(base + "/api/version")[1])["version"] != v1
    nodes = {n["id"] for n in json.loads(_get(base + "/api/state")[1])["views"]["architecture"]["nodes"]}
    assert "component:cache" in nodes


def _raw(url, method="GET", body=None, headers=None):
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        with e:
            return e.code, dict(e.headers)


def test_the_server_answers_only_localhost_json_and_cannot_be_framed(tmp_path, studio):
    """A foreign Host is refused (DNS rebinding), a non-JSON POST too (no simple-form CSRF), and
    no other site may frame the page (clickjacking Resolve or Choose)."""
    write_model(tmp_path)
    base = studio(tmp_path, "demo")
    assert _raw(base + "/api/state", headers={"Host": "evil.example"})[0] == 403
    assert _raw(base + "/api/comments", "POST", b'{"target": "component:api", "body": "x"}',
                {"Host": "evil.example", "Content-Type": "application/json"})[0] == 403
    assert _raw(base + "/api/comments", "POST", b"target=component:api", {"Content-Type": "text/plain"})[0] == 415
    status, headers = _raw(base + "/")
    assert status == 200 and headers.get("X-Frame-Options") == "DENY"
    assert "frame-ancestors 'none'" in headers.get("Content-Security-Policy", "")
