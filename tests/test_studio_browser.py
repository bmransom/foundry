"""spec-studio browser checks (tasks.md T4f): Playwright drives the page for the criteria
only a browser can show. Each test serves a throwaway copy of a model, opens a fresh page,
and fails on any script error. Locally the tests skip when no browser is installed
(`uv run playwright install chromium`); in CI they must run.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import threading
import urllib.request
from urllib.parse import unquote

import pytest

pytest.importorskip("playwright.sync_api")
from playwright.sync_api import Error as PlaywrightError  # noqa: E402
from playwright.sync_api import expect, sync_playwright  # noqa: E402

from foundry.studio.events import EventLog  # noqa: E402
from foundry.studio.load import load_model  # noqa: E402
from foundry.studio.review import post_comment, reply, resolve_comment  # noqa: E402
from foundry.studio.server import make_server  # noqa: E402
from studio_delta_fixtures import write_delta  # noqa: E402
from studio_fixtures import copy_sample  # noqa: E402

pytestmark = pytest.mark.skipif(shutil.which("dot") is None and not os.environ.get("CI"),
                                reason="Graphviz dot not installed (CI installs it)")


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        try:
            b = p.chromium.launch()
        except PlaywrightError as e:
            if os.environ.get("CI"):
                raise
            pytest.skip(f"no Playwright browser ({e.message.splitlines()[0]}); run: uv run playwright install chromium")
        yield b
        b.close()


class Studio:
    def __init__(self, page, url, errors):
        self.page, self.url, self.errors = page, url, errors

    def state(self) -> dict:
        with urllib.request.urlopen(self.url + "api/state", timeout=10) as r:
            return json.loads(r.read())

    def card(self, element_id):
        return self.page.locator(f'#view-architecture g.node[data-anchor="{element_id}"]')

    def box(self, element_id):
        return self.card(element_id).bounding_box()


@pytest.fixture
def studio(browser):
    opened = []

    def open_(repo_root, feature, context=None):
        httpd = make_server(repo_root, feature, port=0)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{httpd.server_address[1]}/"
        context = context or browser.new_context(viewport={"width": 1600, "height": 960})
        page = context.new_page()
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        page.wait_for_selector("#side-body .tr")
        page.click('.tabs [data-view="architecture"]')
        opened.append((httpd, context))
        return Studio(page, url, errors)

    yield open_
    for httpd, context in opened:
        context.close()
        httpd.shutdown()
        httpd.server_close()


def test_the_workbench_lays_out_every_region(tmp_path, studio):
    """AC-8.1"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    for region in (".activity", ".sidebar", ".tabs", ".crumbs", ".inspector", ".panel", ".status"):
        expect(s.page.locator(region).first).to_be_visible()
    assert s.errors == []


def test_the_palette_finds_an_element_by_fuzzy_name(tmp_path, studio):
    """AC-8.2"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.page.keyboard.press("ControlOrMeta+k")
    expect(s.page.locator("#palette")).to_be_visible()
    s.page.keyboard.type("rendr")
    expect(s.page.locator(".pal-item.on .pl")).to_have_text("renderer")
    s.page.keyboard.press("Enter")
    expect(s.page.locator("#palette")).to_be_hidden()
    assert unquote(s.page.evaluate("location.hash")) == "#component:renderer"
    assert s.errors == []


def test_selecting_an_element_fills_the_inspector(tmp_path, studio):
    """AC-8.3: definition site, relations, traced requirements, decisions, comments."""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.card("component:renderer").click()
    insp = s.page.locator("#insp")
    expect(insp.locator("h2")).to_contain_text("renderer")
    headings = " | ".join(h.strip().lower() for h in insp.locator("h3").all_text_contents())
    for part in ("definition", "depends on", "used by", "decisions", "comments"):
        assert part in headings, headings
    assert s.errors == []


def test_the_definition_links_to_the_same_line_in_the_editor(tmp_path, studio):
    """AC-8.7"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.card("component:renderer").click()
    href = s.page.locator('#insp a[href^="vscode://file/"]').first.get_attribute("href")
    where = s.state()["definitions"]["component:renderer"]
    assert href.endswith(f"/{where}") and href.startswith(f"vscode://file/{tmp_path.resolve()}"), (href, where)
    assert s.errors == []


def test_the_explorer_decorates_every_element_with_its_change(tmp_path, studio):
    """AC-8.6: A / M / U / I, as a source-control view does."""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    decorations = s.state()["decorations"]
    for element_id, letter in (("component:foundry-studio", "A"), ("component:cli", "M")):
        assert decorations[element_id] == letter
        expect(s.page.locator(f'#side-body .tr[data-anchor="{element_id}"] .deco.{letter}')).to_be_visible()
    assert s.errors == []


def _drag(page, box, dx, dy):
    x, y = box["x"] + box["width"] / 2, box["y"] + 14  # the card's title bar
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + dx, y + dy, steps=8)
    page.mouse.up()


def test_dragging_a_card_moves_it_with_its_edges(tmp_path, studio):
    """AC-1.3"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    edge = s.page.locator('#view-architecture g.edge[data-anchor="interaction:renderer->dot"] path.line')
    before, path_before = s.box("component:renderer"), edge.get_attribute("d")
    _drag(s.page, before, 120, 80)
    after = s.box("component:renderer")
    assert abs((after["x"] - before["x"]) - 120) < 4 and abs((after["y"] - before["y"]) - 80) < 4, (before, after)
    assert edge.get_attribute("d") != path_before, "the edge follows the card"
    assert s.errors == []


def test_a_dragged_card_stays_where_it_was_left_after_reopening(tmp_path, studio, browser):
    """AC-1.5: positions persist per browser until the layout is reset."""
    copy_sample(tmp_path)
    context = browser.new_context(viewport={"width": 1600, "height": 960})
    s = studio(tmp_path, "spec-studio", context)
    _drag(s.page, s.box("component:renderer"), 120, 80)
    moved = s.box("component:renderer")
    s.page.reload()
    s.page.wait_for_selector('#view-architecture g.node[data-anchor="component:renderer"]')
    again = s.box("component:renderer")
    assert abs(again["x"] - moved["x"]) < 2 and abs(again["y"] - moved["y"]) < 2, (moved, again)
    assert s.errors == []


def test_double_clicking_a_card_zooms_to_fit_it(tmp_path, studio):
    """AC-1.4"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.page.keyboard.press("0")  # fit the whole board first
    zoom_before = s.page.locator("#pct").inner_text()
    s.card("component:renderer").dblclick()
    expect(s.page.locator("#pct")).not_to_have_text(zoom_before)
    board = s.page.locator("#view-architecture svg").first.bounding_box()
    card = s.box("component:renderer")
    centre = (card["x"] + card["width"] / 2, card["y"] + card["height"] / 2)
    assert board["x"] < centre[0] < board["x"] + board["width"] and board["y"] < centre[1] < board["y"] + board["height"]
    assert s.errors == []


def test_selecting_one_copy_of_a_decision_highlights_every_copy(tmp_path, studio):
    """AC-6.10: the delta fixture's decision affects two cards."""
    write_delta(tmp_path)
    s = studio(tmp_path, "demo")
    copies = s.page.locator('#view-architecture [data-anchor="decision:report-format"]')
    assert copies.count() >= 2
    box = copies.first.bounding_box()
    s.page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    for i in range(copies.count()):
        expect(copies.nth(i)).to_have_class(re.compile(r"\bselected\b"))
    assert s.errors == []


def test_n_moves_the_canvas_to_the_next_problem(tmp_path, studio):
    """AC-7.4"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    first = s.state()["punch"][0]["target"]
    s.page.locator("body").click(position={"x": 5, "y": 300})  # focus the page, not an input
    s.page.keyboard.press("n")
    current = s.page.locator("#panel-body .prow.current")
    expect(current).to_be_visible()
    assert unquote(s.page.evaluate("location.hash")) == f"#{first}"
    expect(current.locator(".loc")).to_have_text(re.compile(r"^roadmap/specs/spec-studio/\S+:\d+$"))  # AC-7.11
    assert s.errors == []


def test_the_comments_view_lists_every_comment_with_its_status(tmp_path, studio):
    """AC-3.1"""
    path = copy_sample(tmp_path)
    model = load_model(path)
    post_comment(path.parent, model, "component:renderer", "open one")
    post_comment(path.parent, model, "component:dot", "settled one")
    resolve_comment(path.parent, "c2")
    s = studio(tmp_path, "spec-studio")
    s.page.click('.activity [data-act="comments"]')
    s.page.click('#side-body [data-filter="all"]')
    threads = s.page.locator("#side-body .threads .thread")
    expect(threads).to_have_count(2)
    expect(s.page.locator("#side-body .thread.open")).to_contain_text("open one")
    expect(s.page.locator("#side-body .thread.resolved")).to_contain_text("settled one")
    assert s.errors == []


def test_a_thread_awaiting_the_agent_is_marked_until_the_agent_replies(tmp_path, studio):
    """AC-9.5"""
    path = copy_sample(tmp_path)
    post_comment(path.parent, load_model(path), "component:renderer", "why dot?")
    s = studio(tmp_path, "spec-studio")
    s.page.click('.activity [data-act="comments"]')
    mark = s.page.locator("#side-body .thread .waiting")
    expect(mark).to_be_visible()
    reply(path.parent, "c1", "agent", "it lays out; the page draws")
    expect(mark).to_have_count(0, timeout=6000)  # the page polls every 1.5 s
    assert any(e["event"] == "comment.replied" for e in EventLog(path.parent).read()[0])
    assert s.errors == []


def test_cmd_b_hides_the_side_bar(tmp_path, studio):
    """AC-3.3"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.page.locator("body").click(position={"x": 5, "y": 300})
    s.page.keyboard.press("ControlOrMeta+b")
    expect(s.page.locator("body")).to_have_class(re.compile(r"\bno-side\b"))
    assert s.page.locator(".sidebar").bounding_box()["width"] < 2
    s.page.keyboard.press("ControlOrMeta+b")
    expect(s.page.locator("body")).not_to_have_class(re.compile(r"\bno-side\b"))
    assert s.errors == []


def test_double_clicking_a_context_group_zooms_to_fit_it(tmp_path, studio):
    """AC-1.7"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.page.keyboard.press("0")
    zoom_before = s.page.locator("#pct").inner_text()
    state = s.state()
    groups = (state["focus_views"] if state["has_focus"] else state["views"])["architecture"]["groups"]  # the drawn scope
    labels = [(g, s.page.locator("#view-architecture g.group text.group-label", has_text=g["label"]).first) for g in groups]
    group, label = next((g, loc) for g, loc in labels if loc.is_visible())  # a label another card covers cannot be clicked
    label.dblclick()
    expect(s.page.locator("#pct")).not_to_have_text(zoom_before)
    s.page.wait_for_timeout(400)
    board = s.page.locator("#view-architecture svg").first.bounding_box()
    for member in group["members"]:  # the clicked group, not another
        box = s.box(member)
        assert board["x"] <= box["x"] and box["x"] + box["width"] <= board["x"] + board["width"], member
        assert board["y"] <= box["y"] and box["y"] + box["height"] <= board["y"] + board["height"], member
    assert s.errors == []


def test_the_scope_toggle_switches_between_focus_and_system(tmp_path, studio):
    """AC-6.4 (and T3c's gate): System shows the whole model, Focus hides what the feature does not reach."""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    outside = '#view-architecture g.node[data-anchor="component:ledger"]'
    s.page.click('[data-scope="system"]')
    expect(s.page.locator(outside)).to_have_count(1)
    s.page.click('[data-scope="focus"]')
    expect(s.page.locator(outside)).to_have_count(0)
    assert s.errors == []


def test_selecting_an_element_offers_a_comment_composer_anchored_to_it(tmp_path, studio):
    """AC-2.1"""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.card("component:renderer").click()
    composer = s.page.locator("#new-body")
    expect(composer).to_be_visible()
    s.page.keyboard.press("Enter")
    expect(composer).to_be_focused()
    composer.fill("why a separate renderer?")
    s.page.keyboard.press("ControlOrMeta+Enter")
    expect(s.page.locator("#insp .thread")).to_contain_text("why a separate renderer?")
    assert [c["target"] for c in s.state()["comments"]] == ["component:renderer"]
    assert s.errors == []


def test_double_clicking_a_design_card_fits_its_neighbors_too(tmp_path, studio):
    """AC-1.4: renderer's neighbour dot ends up on screen with it."""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.page.keyboard.press("0")
    s.card("component:renderer").dblclick()
    s.page.wait_for_timeout(400)
    board = s.page.locator("#view-architecture svg").first.bounding_box()
    for element_id in ("component:renderer", "component:dot"):
        box = s.box(element_id)
        assert board["x"] <= box["x"] and box["x"] + box["width"] <= board["x"] + board["width"], element_id
        assert board["y"] <= box["y"] and box["y"] + box["height"] <= board["y"] + board["height"], element_id
    assert s.errors == []


def test_reset_puts_a_dragged_design_card_back(tmp_path, studio):
    """AC-1.5: positions persist until the engineer resets the layout."""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    home = s.card("component:renderer").get_attribute("transform")  # board coordinates, not screen
    _drag(s.page, s.box("component:renderer"), 120, 80)
    assert s.card("component:renderer").get_attribute("transform") != home
    s.page.click('[data-zoom="reset"]')
    expect(s.card("component:renderer")).to_have_attribute("transform", home)
    assert s.errors == []


def test_a_thread_the_agent_opened_does_not_wait_for_the_agent(tmp_path, studio):
    """AC-9.5: the last word is the root's when there is no reply."""
    path = copy_sample(tmp_path)
    post_comment(path.parent, load_model(path), "component:renderer", "should dot be optional?", actor="agent")
    s = studio(tmp_path, "spec-studio")
    s.page.click('.activity [data-act="comments"]')
    expect(s.page.locator("#side-body .thread")).to_have_count(1)
    expect(s.page.locator("#side-body .thread .waiting")).to_have_count(0)
    assert s.errors == []


def _decided(tmp_path, recommended=True):
    from test_studio_decisions import DECIDED
    from studio_fixtures import write_model
    write_model(tmp_path, DECIDED if recommended else DECIDED.replace('recommended = "sqlite"\n', ""))


def test_an_open_decision_shows_its_context_options_and_recommendation(tmp_path, studio):
    """AC-7.8"""
    _decided(tmp_path)
    s = studio(tmp_path, "demo")
    s.page.click('#side-body .tr[data-anchor="decision:d1"]')
    insp = s.page.locator("#insp")
    expect(insp).to_contain_text("Which store backs the API?")
    expect(insp).to_contain_text("Reads dominate; writes are rare.")
    expect(insp.locator(".opt")).to_have_count(2)
    expect(insp.locator(".opt", has_text="sqlite").locator(".rec")).to_have_text("Recommended")
    expect(insp.locator(".opt", has_text="sqlite")).to_contain_text("single writer")
    expect(insp.locator(".opt", has_text="postgres")).to_contain_text("more to run")
    assert s.errors == []


def test_an_open_decision_without_a_recommendation_says_so(tmp_path, studio):
    """design.md Public surface, Decision: the Inspector says when the agent has not recommended."""
    _decided(tmp_path, recommended=False)
    s = studio(tmp_path, "demo")
    s.page.click('#side-body .tr[data-anchor="decision:d1"]')
    expect(s.page.locator("#insp")).to_contain_text("No recommendation yet")
    assert s.errors == []


def test_an_impacted_element_shows_why(tmp_path, studio):
    """AC-8.5: the dependency path from the element to the change that impacts it."""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    paths = s.state()["impact_paths"]["architecture"]
    element_id, path = next(iter(sorted(paths.items())))
    s.page.click('[data-scope="system"]')
    s.page.evaluate(f"select({json.dumps(element_id)})")
    chain = s.page.locator("#insp .chain")
    expect(s.page.locator("#insp h3", has_text="Why impacted")).to_be_visible()
    for step in path:
        expect(chain).to_contain_text(step.split(":", 1)[1])
    assert s.errors == []


def test_only_a_settled_selection_is_logged(tmp_path, studio):
    """AC-9.3: a selection that rests 800 ms is logged; one that moves on sooner is not."""
    import time
    path = copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    s.card("component:renderer").click()
    s.card("component:dot").click()  # within 800 ms: renderer never settled
    deadline, selected = time.time() + 5, []
    while time.time() < deadline and not selected:
        selected = [e["target"] for e in EventLog(path.parent).read()[0] if e["event"] == "selected"]
        time.sleep(0.2)
    time.sleep(1.2)
    selected = [e["target"] for e in EventLog(path.parent).read()[0] if e["event"] == "selected"]
    assert selected == ["component:dot"], selected
    assert s.errors == []


def test_the_explorer_shows_each_elements_open_comment_count(tmp_path, studio):
    path = copy_sample(tmp_path)
    post_comment(path.parent, load_model(path), "component:renderer", "one open comment")
    s = studio(tmp_path, "spec-studio")
    s.page.evaluate('select("component:renderer")')
    expect(s.page.locator('#side-body .tr[data-anchor="component:renderer"] .tc')).to_have_text("1")
    assert s.errors == []


def test_a_location_without_a_line_opens_the_whole_file(tmp_path, studio):
    """AC-7.11: a missing block's location is a bare path; it must not lose a character."""
    copy_sample(tmp_path)
    s = studio(tmp_path, "spec-studio")
    assert s.page.evaluate('locationOf("roadmap/specs/demo/design.md")') == ["roadmap/specs/demo/design.md", 1]
    assert s.page.evaluate('locationOf("roadmap/specs/demo/design.md:7")') == ["roadmap/specs/demo/design.md", 7]
    assert s.errors == []


def test_the_page_redraws_when_the_model_changes(tmp_path, studio):
    """AC-1.2, the page half: a component added to the model appears without a reload."""
    from studio_fixtures import MINIMAL, write_model
    path = write_model(tmp_path)
    s = studio(tmp_path, "demo")
    expect(s.card("component:cache")).to_have_count(0)
    path.write_text(MINIMAL.replace('[[component]]\nname = "db"', '[[component]]\nname = "cache"\nkind = "store"\nsummary = "a cache"\n\n[[component]]\nname = "db"'), encoding="utf-8")
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 1_000_000))
    expect(s.card("component:cache")).to_have_count(1, timeout=8000)
    assert s.errors == []


def test_the_status_bar_shows_a_folded_features_fold_date(tmp_path, studio):
    """AC-10.6"""
    from foundry.studio.fold import fold
    write_delta(tmp_path)
    entry = fold(tmp_path, "demo")
    s = studio(tmp_path, "demo")
    expect(s.page.locator("#status")).to_contain_text(f"Folded {entry.folded_on.isoformat()}")
    assert s.errors == []


def test_the_status_bar_shows_no_fold_date_while_a_feature_is_in_flight(tmp_path, studio):
    """AC-10.6"""
    write_delta(tmp_path)
    s = studio(tmp_path, "demo")
    expect(s.page.locator("#status")).to_contain_text("Model")
    expect(s.page.locator("#status")).not_to_contain_text("Folded")


def test_f12_on_a_folded_element_opens_its_features_file(tmp_path, studio):
    """T7: a definition from a fold opens the folded feature's model, listed beside the others."""
    from foundry.studio.fold import fold
    write_delta(tmp_path)
    fold(tmp_path, "demo")
    later = (tmp_path / "roadmap/specs/demo/design-model.toml").read_text(encoding="utf-8")
    later = later.replace('feature = "demo"', 'feature = "later"').replace('name = "reporter"', 'name = "viewer"')
    later = later.replace("component:reporter", "component:viewer").replace('id = "component:core"', 'id = "component:reporter"')
    later = later.replace('"component:viewer", "component:core"', '"component:viewer", "component:reporter"')
    later = later.replace('id = "report-format"', 'id = "view-format"')
    path = tmp_path / "roadmap/specs/later/design-model.toml"
    path.parent.mkdir(parents=True)
    path.write_text(later, encoding="utf-8")
    s = studio(tmp_path, "later")
    assert s.state()["error"] is None, s.state()["error"]
    s.card("component:reporter").click()
    s.page.keyboard.press("F12")
    expect(s.page.locator("#src-bar .mono")).to_have_text("roadmap/specs/demo/design-model.toml")
    expect(s.page.locator("#src-bar button.on")).to_have_text("demo")
    expect(s.page.locator("#src-bar button")).to_have_text(["Feature model", "demo", "System model"])
    assert s.errors == []


def test_the_changes_view_lists_added_modified_used_and_impacted(tmp_path, studio):
    """AC-8.8"""
    from studio_delta_fixtures import DELTA
    write_delta(tmp_path, DELTA + '\n[[touch]]\nid = "component:other"\nchange = "use"\nnote = "reads its output"\n')
    s = studio(tmp_path, "demo")
    s.page.click('.activity [data-act="changes"]')
    rows = s.page.locator("#side-body .tr")
    expect(rows.first).to_be_visible()
    texts = [x.upper() for x in rows.all_inner_texts()]  # group headings render in capitals
    groups = [x.split(" (")[0].strip() for x in texts if x.split(" (")[0].strip() in ("ADDED", "MODIFIED", "USES", "IMPACT")]
    assert groups == ["ADDED", "MODIFIED", "USES", "IMPACT"], texts
    for member in ("REPORTER", "CORE", "OTHER", "CLI"):
        assert any(x.startswith(member) for x in texts), (member, texts)
    assert s.errors == []


def test_the_activity_panel_shows_the_event_log(tmp_path, studio):
    """AC-9.8"""
    path = write_delta(tmp_path)
    s = studio(tmp_path, "demo")
    post_comment(path.parent, load_model(path), "component:core", "why modify core?")
    s.page.click('.panel-tabs [data-ptab="activity"]')
    row = s.page.locator("#panel-body .act-row", has_text="comment.posted")
    expect(row).to_be_visible()
    expect(row).to_contain_text("engineer")
    expect(row).to_contain_text("component:core")
    assert s.errors == []


def test_a_removed_element_is_struck_red_on_the_canvas_and_listed_removed(tmp_path, studio):
    """AC-10.8"""
    from studio_delta_fixtures import DELTA
    write_delta(tmp_path, DELTA + '\n[[touch]]\nid = "component:other"\nchange = "remove"\nnote = "folded into core"\n')
    s = studio(tmp_path, "demo")
    card = s.card("component:other")
    expect(card).to_have_class(re.compile(r"\btier-change\b.*\bremove\b"))
    assert "line-through" in card.locator(".title").evaluate("e => getComputedStyle(e).textDecorationLine")
    red = s.page.evaluate("() => getComputedStyle(document.documentElement).getPropertyValue('--removed').trim()")
    assert red, "a --removed token"
    stroke = card.locator(".card").evaluate("e => getComputedStyle(e).stroke")
    probe = s.page.evaluate(f"() => {{ const d = document.createElement('div'); d.style.color = '{red}'; document.body.append(d);"
                            " const c = getComputedStyle(d).color; d.remove(); return c; }")
    assert stroke == probe, (stroke, probe)
    expect(s.page.locator('#view-architecture g.edge[data-anchor="interaction:other->store"]')).to_have_class(re.compile(r"\bremoved\b"))
    expect(card.locator(".badge text")).to_have_text("Removed")
    expect(s.page.locator('#side-body .tr[data-anchor="component:other"] .deco')).to_have_text("D")
    s.page.click('.activity [data-act="changes"]')
    expect(s.page.locator("#side-body .tr", has_text="Removed")).to_be_visible()
    assert s.errors == []
