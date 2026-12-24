from scele.models import Activity, AssignmentStatus, Deadline, Post, Section
from scele.output import _md


def test_list_of_models_becomes_a_table_with_escaped_pipes():
    out = _md([Deadline(name="HW | 1", course="DDP2", when="2026-03-02 09:00 WIB")])
    lines = out.splitlines()
    assert lines[0].startswith("| name | course |")
    assert lines[1].startswith("|") and "---" in lines[1]
    assert "HW \\| 1" in lines[2]


def test_empty_list_and_dict():
    assert _md([]) == "_(empty)_"
    assert _md({"ok": True, "n": 2}) == "- **ok**: true\n- **n**: 2"


def test_sections_and_posts():
    sec = Section(name="Week 1", summary="", activities=[Activity("5", "resource", "Slides", "u")])
    assert _md([sec]) == "## Week 1\n\n- [resource] Slides (`5`)"
    post = Post(id="1", author="Aimee", created="d", subject="Hi", body="line1\n\nline2")
    assert _md([post]) == "### Hi — Aimee (d)\n\n> line1\n>\n> line2"


def test_assignment_status():
    a = AssignmentStatus(cmid="2", name="HW", fields={"Submission status": "SUBMITTED"},
                         files=[{"name": "a.pdf", "url": "https://x/a.pdf"}])
    assert _md(a) == ("# HW\n\n- **Submission status**: SUBMITTED"
                      "\n\n## Files\n\n- [a.pdf](https://x/a.pdf)")


def test_course_outline_shows_activity_description():
    sec = Section(name="Week 1", summary="", activities=[
        Activity("5", "label", "Submit ...", "", description="Submit the form\nby Friday"),
        Activity("6", "resource", "Slides", "u")])
    out = _md([sec])
    assert "- [label] Submit ... (`5`)\n\n  Submit the form\n  by Friday\n" in out
    assert "- [resource] Slides (`6`)" in out
