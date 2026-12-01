"""Browser flows against the fake SCELE. Needs `make ui` and `pip install -e ".[e2e]"`."""

import os
import threading

import pytest

playwright = pytest.importorskip("playwright.sync_api")

import fake_moodle  # noqa: E402
from scele.ui import assets  # noqa: E402
from scele.ui.server import UIServer  # noqa: E402
from ui_support import isolate  # noqa: E402

if not (assets.PACKAGED / "index.html").is_file():
    pytest.skip("web UI is not built (make ui)", allow_module_level=True)

expect = playwright.expect


@pytest.fixture(scope="module")
def browser():
    with playwright.sync_playwright() as p:
        instance = p.chromium.launch(channel=os.environ.get("SCELE_E2E_CHANNEL") or None)
        yield instance
        instance.close()


@pytest.fixture
def stack(monkeypatch, tmp_path):
    moodle = fake_moodle.start()
    isolate(monkeypatch, tmp_path, moodle.base)
    server = UIServer(assets.PACKAGED)
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    yield server, moodle.state
    server.shutdown()
    server.server_close()
    moodle.shutdown()
    moodle.server_close()


@pytest.fixture
def page(browser, stack):
    context = browser.new_context(viewport={"width": 1280, "height": 800})
    tab = context.new_page()
    tab.errors = []
    tab.on("pageerror", lambda e: tab.errors.append(str(e)))
    tab.goto(stack[0].launch_url)
    tab.get_by_label("Username").fill("student")
    tab.get_by_label("Password").fill("password")
    tab.get_by_role("button", name="Sign in").click()
    expect(tab.get_by_role("heading", name="My courses")).to_be_visible()
    yield tab
    assert tab.errors == []
    context.close()


def go(page, stack, path):
    page.goto(f"http://127.0.0.1:{stack[0].port}{path}")


def test_open_a_course_and_use_tabs(page):
    page.get_by_role("link", name="Platform-Based Programming").click()
    expect(page.get_by_role("heading", name="Platform-Based Programming")).to_be_visible()
    section = page.get_by_role("button", name="Week 1")
    expect(page.get_by_role("link", name="Weekly Quiz")).to_be_visible()
    section.click()
    expect(page.get_by_role("link", name="Weekly Quiz")).to_be_hidden()
    page.get_by_role("tab", name="grades").click()
    page.get_by_label("Target course grade").fill("90")
    page.get_by_role("button", name="Calculate").click()
    expect(page.get_by_text("90% is still achievable")).to_be_visible()


@pytest.mark.parametrize("path,text", [
    ("/deadlines/", "Lab 3: Binary Heaps is due"),
    ("/calendar/", "Times are in WIB"),
    ("/grades/", "Course total"),
    ("/notifications/", "Grade released"),
    ("/catalog/?category=11", "Advanced Programming"),
    ("/course/?id=101&tab=forums", "Discussion Forum"),
    ("/course/?id=101&tab=assignments", "Assignment 1: Django Models"),
    ("/course/?id=101&tab=resources", "syllabus.pdf"),
    ("/course/?id=101&tab=quizzes", "Weekly Quiz"),
    ("/course/?id=101&tab=people", "Dr. Budi Santoso"),
    ("/course/?id=101&tab=info", "Odd Term"),
])
def test_every_screen_loads(page, stack, path, text):
    go(page, stack, path)
    expect(page.get_by_text(text).first).to_be_visible()
    expect(page.get_by_text("Something went wrong")).to_have_count(0)


def test_search(page, stack):
    go(page, stack, "/search/")
    page.get_by_label("Search for").fill("django")
    page.get_by_role("button", name="Search", exact=True).click()
    expect(page.get_by_role("link", name="Assignment 1: Django Models")).to_be_visible()


def test_read_a_thread_and_reply(page, stack):
    go(page, stack, "/forum/?id=1002&course=101")
    page.get_by_role("link", name="Question about Assignment 1").click()
    page.get_by_role("button", name="Reply").click()
    page.get_by_label("Your reply to Dewi Lestari").fill("Yes, add it.")
    page.get_by_role("button", name="Review reply").click()
    assert len(stack[1].posts[910]) == 1
    page.get_by_role("button", name="Post reply").click()
    expect(page.get_by_role("article").filter(has_text="Yes, add it.")).to_be_visible()


def test_new_discussion_and_subscribe(page, stack):
    go(page, stack, "/forum/?id=1002&course=101")
    page.get_by_role("button", name="Subscribe", exact=True).click()
    expect(page.get_by_text("Subscribed to this forum")).to_be_visible()
    page.get_by_role("button", name="New discussion").click()
    page.get_by_label("Subject").fill("Office hours")
    page.get_by_label("Message").fill("When are they?")
    page.get_by_role("button", name="Post discussion").click()
    expect(page.get_by_role("link", name="Office hours")).to_be_visible()


def test_submit_a_file(page, stack, tmp_path):
    work = tmp_path / "answer.pdf"
    work.write_bytes(b"%PDF answer")
    go(page, stack, "/assignment/?id=1003")
    page.get_by_label("File to upload").set_input_files(str(work))
    page.get_by_role("button", name="Submit for grading").click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_text("answer.pdf")).to_be_visible()
    assert stack[1].submissions == {}
    dialog.get_by_role("button", name="Submit for grading").click()
    expect(page.get_by_text("SUBMITTED", exact=True)).to_be_visible()
    assert stack[1].submissions[501]["files"] == ["answer.pdf"]


def test_save_a_text_draft(page, stack):
    go(page, stack, "/assignment/?id=1003")
    page.get_by_role("tab", name="Online text").click()
    page.get_by_label("Your answer").fill("First attempt")
    page.get_by_role("button", name="Save draft").click()
    page.get_by_role("dialog").get_by_role("button", name="Save draft").click()
    expect(page.get_by_text("Draft saved")).to_be_visible()
    assert stack[1].submissions[501]["status"] == "draft"


def test_enrol(page, stack):
    go(page, stack, "/course/?id=104")
    page.get_by_role("button", name="Enrol in this course").click()
    page.get_by_role("button", name="Enrol", exact=True).click()
    expect(page.get_by_role("tab", name="contents")).to_be_visible()
    assert 104 in stack[1].enrolled


def test_command_palette_and_nickname(page, stack):
    go(page, stack, "/course/?id=101")
    page.get_by_role("button", name="Add nickname").click()
    page.get_by_role("textbox", name="Nickname").fill("web")
    page.get_by_role("button", name="Save").click()
    expect(page.get_by_role("button", name="web")).to_be_visible()
    page.keyboard.press("ControlOrMeta+k")
    page.get_by_placeholder("Jump to a course or page").fill("data struct")
    page.keyboard.press("Enter")
    expect(page.get_by_role("heading", name="Data Structures and Algorithms")).to_be_visible()


def test_hostile_html_does_not_run(page):
    page.get_by_role("button", name="Library opening hours").click()
    expect(page.get_by_text("Hostile sample")).to_be_visible()
    page.wait_for_timeout(500)
    assert page.evaluate("window.__pwned") is None
    bad = "main .rich script, main .rich iframe, main .rich form, main .rich [onerror], main .rich a[href^=javascript]"
    assert page.locator(bad).count() == 0


def test_sign_out(page):
    page.get_by_role("button", name="Sign out").click()
    expect(page.get_by_role("button", name="Sign in")).to_be_visible()
