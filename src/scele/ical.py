"""Render calendar events as an RFC 5545 iCalendar document."""

import time

from .models import CalendarEvent
from .textutil import parse_wib

_EVENT_SECONDS = 1800


def _escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,")
            .replace("\r\n", "\\n").replace("\n", "\\n"))


def _fold(line: str) -> str:
    """Fold to 75 octets per line, never splitting a UTF-8 character."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line
    parts, cur, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        limit = 75 if not parts else 74
        if size + n > limit:
            parts.append(cur)
            cur, size = "", 0
        cur += ch
        size += n
    parts.append(cur)
    return "\r\n ".join(parts)


def _utc(epoch: int) -> str:
    return time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(epoch))


def build(events: list[CalendarEvent], now: int | None = None) -> str:
    """Return the .ics text for `events`; events with an unparseable time are skipped."""
    stamp = _utc(int(now if now is not None else time.time()))
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//scele-cli//EN",
             "CALSCALE:GREGORIAN", "X-WR-CALNAME:SCELE"]
    for e in events:
        start = parse_wib(e.when)
        if start is None:
            continue
        lines += [
            "BEGIN:VEVENT",
            f"UID:scele-{e.id}@scele.cs.ui.ac.id",
            f"DTSTAMP:{stamp}",
            f"DTSTART:{_utc(start)}",
            f"DTEND:{_utc(start + _EVENT_SECONDS)}",
            f"SUMMARY:{_escape(e.name)}",
        ]
        if e.description:
            lines.append(f"DESCRIPTION:{_escape(e.description)}")
        if e.type:
            lines.append(f"CATEGORIES:{_escape(e.type)}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(ln) for ln in lines) + "\r\n"
