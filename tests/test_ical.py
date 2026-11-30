from scele.ical import build
from scele.models import CalendarEvent
from scele.textutil import parse_wib, wib


def test_parse_wib_round_trips():
    epoch = 1_800_000_000 - (1_800_000_000 % 60)
    assert parse_wib(wib(epoch)) == epoch
    assert parse_wib("") is None
    assert parse_wib("garbage") is None


def test_build_emits_utc_events_and_escapes_text():
    ev = CalendarEvent(id="7", name="Lecture; room A, floor 2", when="2026-03-02 09:00 WIB",
                       type="Course event", description="line1\nline2")
    text = build([ev, CalendarEvent(id="8", name="no time", when="")], now=0)
    assert text.startswith("BEGIN:VCALENDAR\r\n") and text.endswith("END:VCALENDAR\r\n")
    assert text.count("BEGIN:VEVENT") == 1
    assert "DTSTART:20260302T020000Z" in text
    assert "SUMMARY:Lecture\\; room A\\, floor 2" in text
    assert "DESCRIPTION:line1\\nline2" in text


def test_long_lines_are_folded_to_75_octets():
    ev = CalendarEvent(id="1", name="é" * 80, when="2026-03-02 09:00 WIB")
    for line in build([ev]).split("\r\n"):
        assert len(line.encode("utf-8")) <= 75
