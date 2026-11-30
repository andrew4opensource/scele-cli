"""grade-summary, quizzes, search, since and submit --dry-run, against canned payloads."""

import time

import pytest
from click.testing import CliRunner

from scele import api, cli
from scele.models import Grade
from scele.session import RequestFailedError
from scele.textutil import parse_span

from test_api import FakeSession


def _g(item, weight, pct, grade="x", type="mod"):
    return Grade(item=item, type=type, grade=grade, percentage=pct, weight=weight)


def test_grade_summary_computes_running_grade_and_needed_score():
    items = [
        _g("Quiz", "20.00 %", "90.00 %"),
        _g("Midterm", "30.00 %", "70.00 %"),
        _g("Final", "50.00 %", "-", grade="-"),
        _g("Total", "", "", type="course"),
    ]
    out = api.summarize_grades("1", items, target=80)
    assert out.items_graded == 2 and out.items_total == 3
    assert out.weight_graded == 50 and out.weight_total == 100
    assert out.current_percent == 78.0
    assert out.max_possible_percent == 89.0
    assert out.needed_percent_on_remaining == 82.0
    assert out.achievable is True


def test_grade_summary_flags_unreachable_target():
    items = [_g("Midterm", "50.00 %", "40.00 %"), _g("Final", "50.00 %", "-", grade="-")]
    out = api.summarize_grades("1", items, target=90)
    assert out.needed_percent_on_remaining == 140.0 and out.achievable is False


def test_grade_summary_splits_unweighted_items_equally():
    items = [_g("A", "", "100.00 %"), _g("B", "", "-", grade="-")]
    out = api.summarize_grades("1", items)
    assert out.weight_total == 100 and out.current_percent == 100.0
    assert "split equally" in out.note


def test_grade_summary_scales_leaf_weights_by_category_weight():
    def leaf(name, w, pct, cat, grade="x"):
        g = _g(name, w, pct, grade=grade)
        g.category_id = cat
        return g

    exams = _g("Exams", "40.00 %", "", type="category")
    exams.instance, exams.category_id = "20", "1"
    work = _g("Work", "60.00 %", "", type="category")
    work.instance, work.category_id = "10", "1"
    items = [
        leaf("HW1", "50.00 %", "100.00 %", "10"),
        leaf("HW2", "50.00 %", "100.00 %", "10"),
        leaf("Midterm", "100.00 %", "-", "20", grade="-"),
        work, exams,
    ]
    out = api.summarize_grades("1", items, target=90)
    assert out.weight_total == 100 and out.weight_graded == 60
    assert out.current_percent == 100.0 and out.max_possible_percent == 100.0
    assert out.needed_percent_on_remaining == 75.0
    assert out.note == "weights taken from SCELE"


def test_grade_summary_notes_unweighted_category():
    cat = _g("Work", "", "", type="category")
    cat.instance, cat.category_id = "10", "1"
    a = _g("HW1", "100.00 %", "50.00 %")
    a.category_id = "10"
    assert "treated as 100%" in api.summarize_grades("1", [a, cat]).note


def test_grade_summary_with_nothing_weighted():
    assert "no weighted" in api.summarize_grades("1", []).note


def test_quizzes_status_attempts_and_best_grade():
    now = int(time.time())
    s = FakeSession({
        "mod_quiz_get_quizzes_by_courses": {"quizzes": [
            {"id": 9, "coursemodule": 77, "name": "Quiz 1", "timeopen": now - 100,
             "timeclose": now + 86400, "timelimit": 1800, "attempts": 2, "grade": 10},
            {"id": 10, "coursemodule": 78, "name": "Quiz 0", "timeopen": 0,
             "timeclose": now - 5, "attempts": 0, "grade": 10},
        ]},
        "mod_quiz_get_user_attempts": lambda p: {"attempts": [{"id": 1}] if p["quizid"] == 9 else []},
        "mod_quiz_get_user_best_grade": lambda p: {"hasgrade": p["quizid"] == 9, "grade": 8.5},
    })
    out = api.quizzes(s, "2")
    by = {q.name: q for q in out}
    assert by["Quiz 1"].status == "open" and by["Quiz 1"].attempts_used == 1
    assert by["Quiz 1"].best_grade == "8.5 / 10" and by["Quiz 1"].time_limit == "30 mins"
    assert by["Quiz 0"].status == "closed" and by["Quiz 0"].best_grade == ""


def _search_session():
    outline = [{"name": "Week 1", "summary": "", "modules": [
        {"id": 1, "modname": "resource", "name": "Slides Rekursi", "url": "u1"},
        {"id": 2, "modname": "assign", "name": "Tugas 1", "url": "u2"},
        {"id": 3, "modname": "resource", "name": "Slides Graf", "url": "u3"},
    ]}]
    return FakeSession({
        "core_enrol_get_users_courses": [{"id": 5, "shortname": "ADS", "fullname": "Algo"}],
        "core_course_get_contents": outline,
        "mod_assign_get_assignments": {"courses": [{"assignments": [
            {"id": 11, "cmid": 2, "course": 5, "name": "Tugas 1",
             "intro": "<p>Implementasikan rekursi untuk pohon</p>"}]}]},
    })


def test_search_matches_activities_and_assignment_instructions():
    s = _search_session()
    s.course_contents = lambda cid: s.responses["core_course_get_contents"]
    hits = api.search(s, "rekursi")
    assert {(h.kind, h.name) for h in hits} == {("resource", "Slides Rekursi"),
                                                ("assignment", "Tugas 1")}
    assert all(h.course == "ADS" for h in hits)
    assert any("rekursi" in h.snippet.lower() for h in hits if h.kind == "assignment")


def test_search_requires_every_word():
    s = _search_session()
    s.course_contents = lambda cid: s.responses["core_course_get_contents"]
    assert api.search(s, "rekursi graf") == []
    with pytest.raises(RequestFailedError):
        api.search(s, "   ")


def test_since_reports_updates_and_recent_notifications():
    now = int(time.time())
    s = FakeSession({
        "core_enrol_get_users_courses": [{"id": 5, "shortname": "ADS", "fullname": "Algo"}],
        "core_course_get_updates_since": {"instances": [
            {"id": 2, "updates": [{"name": "configuration"}, {"name": "fileareas"}]}]},
        "core_course_get_contents": [{"name": "W1", "modules": [
            {"id": 2, "modname": "assign", "name": "Tugas 1", "url": "u2"}]}],
        "message_popup_get_popup_notifications": {"notifications": [
            {"id": 1, "subject": "fresh", "component": "mod_assign", "timecreated": now - 60},
            {"id": 2, "subject": "stale", "component": "mod_assign", "timecreated": now - 9 * 86400},
        ]},
    })
    s.course_contents = lambda cid: s.responses["core_course_get_contents"]
    out = api.since(s, 2 * 86400)
    assert [(c.kind, c.name) for c in out] == [("update", "Tugas 1"), ("notification", "fresh")]
    assert out[0].detail == "configuration, fileareas"


def test_parse_span():
    assert parse_span("90m") == 5400 and parse_span("2d") == 172800 and parse_span("1w") == 604800
    for bad in ("", "d", "2", "2x", "-1d"):
        with pytest.raises(ValueError):
            parse_span(bad)


def test_since_command_rejects_bad_span():
    assert CliRunner().invoke(cli.main, ["since", "soon"]).exit_code == 2


def _submit_session(due_offset, existing):
    now = int(time.time())
    return FakeSession({
        "core_enrol_get_users_courses": [{"id": 5, "shortname": "ADS", "fullname": "Algo"}],
        "mod_assign_get_assignments": {"courses": [{"assignments": [
            {"id": 11, "cmid": 2, "course": 5, "name": "Tugas 1",
             "duedate": now + due_offset, "cutoffdate": 0}]}]},
        "core_course_get_course_module": {"cm": {"id": 2, "instance": 11, "course": 5,
                                                 "name": "Tugas 1"}},
        "mod_assign_get_submission_status": {"lastattempt": {"submission": existing}},
    })


def test_submit_preview_warns_about_replacing_and_lateness(tmp_path):
    f = tmp_path / "r.pdf"
    f.write_bytes(b"12345")
    existing = {"status": "submitted", "plugins": [{"fileareas": [{"files": [
        {"filename": "old.pdf", "fileurl": "https://x/old.pdf"}]}]}]}
    out = api.submit_preview(_submit_session(-3600, existing), "2", file_path=str(f))
    assert out["overdue"] is True and out["past_cutoff"] is False
    assert out["will_replace"] is True and out["existing_files"] == ["old.pdf"]
    assert out["payload"] == {"type": "file", "name": "r.pdf", "bytes": 5}


def test_failing_preview_does_not_block_an_interactive_submit(monkeypatch):
    sent = []
    monkeypatch.setattr(cli, "_session", lambda ctx: object())
    monkeypatch.setattr(api, "submit_preview",
                        lambda *a, **k: (_ for _ in ()).throw(RequestFailedError("boom")))
    monkeypatch.setattr(api, "submit_text", lambda s, ref, text, final: sent.append(ref) or {"ok": True})
    result = CliRunner().invoke(cli.main, ["-c", "submit", "2", "--text", "hi"], input="y\n")
    assert result.exit_code == 0, result.output
    assert sent == ["2"]


def test_submit_dry_run_never_writes(monkeypatch):
    s = _submit_session(3600, {"status": "new"})
    monkeypatch.setattr(cli, "_session", lambda ctx: s)
    monkeypatch.setattr(api, "submit_text", lambda *a, **k: pytest.fail("must not submit"))
    result = CliRunner().invoke(cli.main, ["-c", "submit", "2", "--text", "hi", "--dry-run"])
    assert result.exit_code == 0, result.output
    assert '"dry_run":true' in result.output and '"will_replace":false' in result.output
