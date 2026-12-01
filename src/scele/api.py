"""High-level SCELE operations, one function per CLI command, over the Moodle
web-service API. Every function takes a :class:`SceleSession`.
"""

import os
import re
import time
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urljoin

import requests

from .models import (
    Activity, Announcement, AssignmentInfo, AssignmentStatus, CalendarEvent, Category,
    Change, Course, CourseDetail, Deadline, Digest, Discussion, Grade, GradeSummary,
    Notification, Person, Post, QuizInfo, Resource, SearchHit, Section,
)
from .session import RequestFailedError, SceleSession, post_same_origin
from .textutil import clean_html, duration, parse_wib, until, wib

_FILE_MODS = {"resource", "folder", "url"}


class CourseNotFoundError(RequestFailedError):
    pass


# ---------------------------------------------------------------- helpers

def _course_module(s: SceleSession, cmid: str) -> dict:
    """Resolve an activity cmid to its {id, instance, course, modname, name, url}."""
    data = s.ws("core_course_get_course_module", cmid=int(cmid))
    cm = (data or {}).get("cm") or {}
    if not cm:
        raise RequestFailedError(f"course module {cmid} not found")
    return cm


def _discussion_url(s: SceleSession, discussion_id) -> str:
    return f"{s.base}/mod/forum/discuss.php?d={discussion_id}"


def _forum_instance_id(s: SceleSession, forum_id: int) -> int:
    """Accept either a forum instance id or an activity cmid; return the instance id.

    `forums` / `course` hand out the activity cmid; `mod_forum_get_forum_discussions`
    only accepts the forum's own instance id.
    """
    try:
        cm = s.ws("core_course_get_course_module", cmid=forum_id) or {}
        inst = (cm.get("cm") or {}).get("instance")
        if inst and (cm.get("cm") or {}).get("modname") == "forum":
            return int(inst)
    except RequestFailedError:
        pass
    return forum_id


def _discussions_for(s: SceleSession, fid: int, perpage: int) -> list[dict] | None:
    """One forum id → its discussions, or None if SCELE rejects the id."""
    for fn, extra in (
        ("mod_forum_get_forum_discussions", {"sortorder": 1}),
        ("mod_forum_get_forum_discussions_paginated",
         {"sortby": "timemodified", "sortdirection": "DESC"}),
    ):
        try:
            data = s.ws(fn, forumid=fid, page=0, perpage=perpage, **extra) or {}
        except RequestFailedError:
            continue
        return data.get("discussions") or []
    return None


def _forum_discussions(s: SceleSession, forum_id: int, perpage: int = 50) -> list[dict]:
    """Discussions in a forum, accepting a forum instance id or an activity cmid."""
    got = _discussions_for(s, forum_id, perpage)
    if got is not None:
        return got
    instance = _forum_instance_id(s, forum_id)
    if instance != forum_id:
        got = _discussions_for(s, instance, perpage)
    return got or []


def _news_forum_id(s: SceleSession) -> str | None:
    forums = s.ws("mod_forum_get_forums_by_courses", courseids=[1]) or []
    for f in forums:
        if f.get("type") == "news":
            return str(f.get("id"))
    return str(forums[0]["id"]) if forums else None


# ---------------------------------------------------------------- courses

def my_courses(s: SceleSession) -> list[Course]:
    """Return the courses the user is enrolled in."""
    data = s.ws("core_enrol_get_users_courses", userid=s.userid()) or []
    out = [
        Course(
            id=str(c.get("id")),
            name=clean_html(c.get("fullname") or c.get("shortname")),
            url=f"{s.base}/course/view.php?id={c.get('id')}",
            shortname=c.get("shortname") or "",
            category=str(c.get("category") or ""),
            progress=round(c["progress"], 1) if isinstance(c.get("progress"), (int, float)) else None,
        )
        for c in data if not c.get("hidden")
    ]
    out.sort(key=lambda c: c.shortname.lower())
    return out


def resolve_course(s: SceleSession, ref: str) -> str:
    want = ref.strip().lower()
    courses = my_courses(s)
    exact = [c for c in courses if c.shortname.lower() == want]
    if len(exact) == 1:
        return exact[0].id
    tokens = want.split()
    hits = [c for c in courses
            if all(t in f"{c.shortname} {c.name}".lower() for t in tokens)]
    if len(hits) == 1:
        return hits[0].id
    if not hits:
        raise CourseNotFoundError(f"no enrolled course matches {ref!r}")
    options = ", ".join(f"{c.id} ({c.shortname})" for c in hits[:6])
    raise CourseNotFoundError(f"{ref!r} matches several courses: {options}")


def course_detail(s: SceleSession, course_id: str) -> CourseDetail:
    """Return metadata for one course: category, dates, teachers, summary."""
    found = s.ws("core_course_get_courses_by_field", field="id", value=int(course_id)) or {}
    courses = found.get("courses") or []
    if not courses:
        raise RequestFailedError(f"course {course_id} not found")
    c = courses[0]
    teachers = [
        {"id": str(t.get("id")), "name": clean_html(t.get("fullname"))}
        for t in (c.get("contacts") or [])
    ]
    return CourseDetail(
        id=str(c.get("id")),
        shortname=c.get("shortname") or "",
        fullname=clean_html(c.get("fullname")),
        category=clean_html(c.get("categoryname")) or str(c.get("categoryid") or ""),
        summary=clean_html(c.get("summary"), 1200),
        summary_html=c.get("summary") or "",
        start=wib(c.get("startdate")),
        end=wib(c.get("enddate")),
        teachers=teachers[:20],
    )


def categories(s: SceleSession, category_id: str | None = None) -> list[Category]:
    """Return course categories, optionally the children of one parent."""
    crit = [{"key": "parent", "value": int(category_id)}] if category_id else []
    data = s.ws("core_course_get_categories", criteria=crit) or []
    return [
        Category(
            id=str(c.get("id")),
            name=clean_html(c.get("name")),
            url=f"{s.base}/course/index.php?categoryid={c.get('id')}",
            course_count=c.get("coursecount"),
        )
        for c in data
    ]


def courses_in_category(s: SceleSession, category_id: str) -> list[Course]:
    """Return the courses listed under a category."""
    data = s.ws("core_course_get_courses_by_field", field="category", value=int(category_id)) or {}
    return [
        Course(
            id=str(c.get("id")),
            name=clean_html(c.get("fullname")),
            url=f"{s.base}/course/view.php?id={c.get('id')}",
            shortname=c.get("shortname") or "",
            category=str(category_id),
        )
        for c in (data.get("courses") or [])
    ]


def course(s: SceleSession, course_id: str) -> list[Section]:
    """Return the section/activity outline of a course."""
    data = s.course_contents(course_id)
    out: list[Section] = []
    for sec in data:
        acts = [
            Activity(
                cmid=str(m.get("id")),
                type=m.get("modname") or "",
                name=clean_html(m.get("name")),
                url=m.get("url") or "",
                section=clean_html(sec.get("name")),
            )
            for m in (sec.get("modules") or [])
        ]
        out.append(Section(
            name=clean_html(sec.get("name")),
            summary=clean_html(sec.get("summary"), 600),
            activities=acts,
            summary_html=sec.get("summary") or "",
        ))
    return out


def _activities(s: SceleSession, course_id: str, modtype: str) -> list[Activity]:
    return [a for sec in course(s, course_id) for a in sec.activities if a.type == modtype]


def forums(s: SceleSession, course_id: str) -> list[Activity]:
    """Return the forums in a course. ``cmid`` is the activity id, as in ``course``."""
    data = s.ws("mod_forum_get_forums_by_courses", courseids=[int(course_id)]) or []
    return [
        Activity(
            cmid=str(f.get("cmid") or f.get("id")),
            type=f.get("type") or "forum",
            name=clean_html(f.get("name")) or "",
            url=f"{s.base}/mod/forum/view.php?id={f.get('cmid') or f.get('id')}",
            section=str(f.get("section") or ""),
        )
        for f in data
    ]


def resources(s: SceleSession, course_id: str) -> list[Resource]:
    """Return downloadable file/folder/url resources in a course."""
    data = s.course_contents(course_id)
    out: list[Resource] = []
    for sec in data:
        for m in (sec.get("modules") or []):
            if m.get("modname") not in _FILE_MODS:
                continue
            files = m.get("contents") or []
            if not files:
                out.append(Resource(cmid=str(m.get("id")), name=clean_html(m.get("name")),
                                    type=m.get("modname") or "", section=clean_html(sec.get("name"))))
            for f in files:
                out.append(Resource(
                    cmid=str(m.get("id")),
                    name=clean_html(m.get("name") or f.get("filename")),
                    type=m.get("modname") or "",
                    fileurl=f.get("fileurl") or "",
                    filename=f.get("filename") or "",
                    filesize=f.get("filesize"),
                    section=clean_html(sec.get("name")),
                    modified=f.get("timemodified"),
                    filepath=f.get("filepath") or "",
                ))
    return out


def assignments(s: SceleSession, course_id: str) -> list[AssignmentInfo]:
    """Return assignments in a course with due dates and grade info."""
    data = s.ws("mod_assign_get_assignments", courseids=[int(course_id)]) or {}
    out: list[AssignmentInfo] = []
    for c in data.get("courses") or []:
        for a in c.get("assignments") or []:
            out.append(_assignment_info(s, a))
    out.sort(key=lambda a: a.due or "9999")
    return out


def _assignment_info(s: SceleSession, a: dict) -> AssignmentInfo:
    cutoff = a.get("cutoffdate") or 0
    due = a.get("duedate") or 0
    return AssignmentInfo(
        id=str(a.get("id")),
        cmid=str(a.get("cmid")),
        course_id=str(a.get("course")),
        name=clean_html(a.get("name")),
        due=wib(due),
        due_in=until(due),
        cutoff=wib(cutoff),
        allow_late=bool(cutoff and due and cutoff > due),
        grade=str(a.get("grade")) if a.get("grade") is not None else "",
        instructions=clean_html(a.get("intro"), 4000),
        instructions_html=a.get("intro") or "",
        team_submission=bool(a.get("teamsubmission")),
        max_attempts=a.get("maxattempts"),
        attachments=[
            {"filename": f.get("filename"), "filesize": f.get("filesize"),
             "fileurl": f.get("fileurl")}
            for f in (a.get("introattachments") or [])
        ],
    )


def assignment_detail(s: SceleSession, ref: str, by_cmid: bool = False) -> AssignmentInfo:
    """Full detail for one assignment, found by instance id OR cmid.

    The two id spaces overlap, so callers that know they hold a cmid pass `by_cmid`.
    """
    want = int(ref)
    ids = [int(c.id) for c in my_courses(s)]
    data = s.ws("mod_assign_get_assignments", courseids=ids) or {}
    for cc in data.get("courses") or []:
        for a in cc.get("assignments") or []:
            if a.get("cmid") == want or (not by_cmid and a.get("id") == want):
                return _assignment_info(s, a)
    raise RequestFailedError(f"assignment {ref} not found in your courses")


def forum(s: SceleSession, forum_id: str, limit: int = 50) -> list[Discussion]:
    """Return the discussion list of a forum (id = forum instance id)."""
    out = []
    for d in _forum_discussions(s, int(forum_id), limit):
        did = d.get("discussion") or d.get("id")
        out.append(Discussion(
            id=str(did),
            name=clean_html(d.get("name") or d.get("subject")),
            url=_discussion_url(s, did),
            author=d.get("userfullname") or "",
            replies=d.get("numreplies"),
            unread=d.get("numunread"),
            created=wib(d.get("created")),
            last_post=wib(d.get("timemodified")),
        ))
    return out


def thread(s: SceleSession, discussion_id: str) -> list[Post]:
    """Return the posts in a discussion thread, nested (parent + depth)."""
    data = s.ws("mod_forum_get_discussion_posts", discussionid=int(discussion_id),
                sortby="created", sortdirection="ASC") or {}
    raw = data.get("posts") or data.get("messages") or []
    out: list[Post] = []
    for p in raw:
        author = p.get("author") if isinstance(p.get("author"), dict) else None
        parent = p.get("parentid") if p.get("parentid") is not None else p.get("parent")
        out.append(Post(
            id=str(p.get("id")),
            author=(author.get("fullname") if author else p.get("userfullname")) or "",
            created=wib(p.get("timecreated") or p.get("created")),
            subject=clean_html(p.get("subject")),
            body=clean_html((p.get("message") if isinstance(p.get("message"), str)
                             else (p.get("message") or {}).get("text")) or ""),
            parent=str(parent) if parent else "",
            body_html=(p.get("message") if isinstance(p.get("message"), str)
                       else (p.get("message") or {}).get("text")) or "",
        ))
    by_id = {p.id: p for p in out}
    memo: dict[str, int] = {}

    def _depth(pid: str) -> int:
        chain: list[str] = []
        seen: set[str] = set()
        cur = pid
        while cur in by_id and cur not in memo and cur not in seen:
            seen.add(cur)
            chain.append(cur)
            cur = by_id[cur].parent
        # -1 so the first resolved node (a root, whose parent is not a post) is 0
        d = memo[cur] if cur in memo else -1
        for node in reversed(chain):
            d += 1
            memo[node] = d
        return memo.get(pid, 0)

    for p in out:
        p.depth = _depth(p.id)
    return out


def assignment(s: SceleSession, cmid: str) -> AssignmentStatus:
    """Return the user's submission status for an assignment (by cmid)."""
    cm = _course_module(s, cmid)
    assignid = int(cm.get("instance"))
    status = s.ws("mod_assign_get_submission_status", assignid=assignid,
                  userid=s.userid()) or {}
    last = status.get("lastattempt") or {}
    sub = last.get("teamsubmission") or last.get("submission") or {}
    files, onlinetext, onlinetext_html = [], "", ""
    for plug in sub.get("plugins") or []:
        for area in plug.get("fileareas") or []:
            for f in area.get("files") or []:
                if f.get("fileurl"):
                    files.append({"name": f.get("filename") or "", "url": f.get("fileurl")})
        for ef in plug.get("editorfields") or []:
            if ef.get("name") == "onlinetext":
                onlinetext = clean_html(ef.get("text"), 2000)
                onlinetext_html = ef.get("text") or ""
    raw = sub.get("status")
    state = {
        "submitted": "SUBMITTED", "submitted_for_grading": "SUBMITTED",
        "draft": "draft", "reopened": "reopened",
    }.get(raw, ("not opened" if raw is None else str(raw)))
    if raw == "new":
        state = "draft" if (files or onlinetext) else "opened, not submitted"
    fields = {
        "Submission status": state,
        "Grading status": last.get("gradingstatus") or "",
        "Team submission": "yes" if last.get("teamsubmission") else "no",
        "Attempt number": str(sub.get("attemptnumber") if sub.get("attemptnumber") is not None else ""),
        "Last modified": wib(sub.get("timemodified")),
    }
    if onlinetext:
        fields["Online text"] = onlinetext
    return AssignmentStatus(cmid=str(cmid), name=clean_html(cm.get("name")),
                            fields={k: v for k, v in fields.items() if v}, files=files,
                            onlinetext_html=onlinetext_html)


def announcements(s: SceleSession) -> list[Announcement]:
    """Return the site-news announcements from the front page."""
    fid = _news_forum_id(s)
    if not fid:
        return []
    out = []
    for d in _forum_discussions(s, int(fid), 25):
        did = d.get("discussion") or d.get("id")
        out.append(Announcement(
            subject=clean_html(d.get("name") or d.get("subject")),
            author=d.get("userfullname") or "",
            date=wib(d.get("created")),
            body=clean_html(d.get("message"), 4000),
            body_html=d.get("message") or "",
            permalink=_discussion_url(s, did),
        ))
    return out


# ---------------------------------------------------------------- grades / calendar / people

def grades(s: SceleSession, course_id: str) -> list[Grade]:
    """Return the user's grade items for a course."""
    data = s.ws("gradereport_user_get_grade_items", courseid=int(course_id),
                userid=s.userid()) or {}
    out = []
    for u in data.get("usergrades") or []:
        for item in u.get("gradeitems") or []:
            rng = ""
            if item.get("grademin") is not None and item.get("grademax") is not None:
                rng = f"{item['grademin']:g}–{item['grademax']:g}"
            out.append(Grade(
                item=clean_html(item.get("itemname")) or item.get("itemtype") or "(item)",
                type=item.get("itemtype") or "",
                grade=clean_html(item.get("gradeformatted")),
                range=clean_html(item.get("rangeformatted")) or rng,
                percentage=clean_html(item.get("percentageformatted")),
                feedback=clean_html(item.get("feedback"), 500),
                feedback_html=item.get("feedback") or "",
                graded=wib(item.get("gradedategraded")),
                weight=clean_html(item.get("weightformatted")),
                category_id=str(item.get("categoryid") or ""),
                instance=str(item.get("iteminstance") or ""),
            ))
    return out


_NUM = re.compile(r"-?\d+(?:[.,]\d+)?")
_AGGREGATE_TYPES = {"course", "category"}


def _number(text: str) -> float | None:
    m = _NUM.search(text or "")
    return float(m.group().replace(",", ".")) if m else None


def summarize_grades(course_id: str, items: list[Grade], target: float | None = None) -> GradeSummary:
    leaves = [g for g in items if g.type not in _AGGREGATE_TYPES]
    cats = {g.instance: g for g in items if g.type == "category" and g.instance}
    raw = [_number(g.weight) for g in leaves]
    by_cat: dict[str, list[int]] = {}
    for i, g in enumerate(leaves):
        by_cat.setdefault(g.category_id, []).append(i)
    missing: list[int] = []
    weights = list(raw)
    for idxs in by_cat.values():
        gaps = [i for i in idxs if raw[i] is None]
        known = sum(raw[i] for i in idxs if raw[i] is not None)
        for i in gaps:
            weights[i] = max(100.0 - known, 0.0) / len(gaps)
        missing += gaps
    unknown_category = False
    for i, g in enumerate(leaves):
        cid, seen = g.category_id, set()
        while cid in cats and cid not in seen:
            seen.add(cid)
            cw = _number(cats[cid].weight)
            if cw is None:
                unknown_category = True
            else:
                weights[i] *= cw / 100
            cid = cats[cid].category_id
    graded = [(w, _number(g.percentage)) for g, w in zip(leaves, weights)
              if _number(g.percentage) is not None and g.grade not in ("", "-")]
    weight_total = sum(weights)
    weight_graded = sum(w for w, _ in graded)
    earned = sum(w * p / 100 for w, p in graded)
    remaining = weight_total - weight_graded
    out = GradeSummary(
        course_id=str(course_id), items_graded=len(graded), items_total=len(leaves),
        weight_graded=round(weight_graded, 2), weight_total=round(weight_total, 2),
        current_percent=round(earned / weight_graded * 100, 2) if weight_graded else None,
        max_possible_percent=round((earned + remaining) / weight_total * 100, 2)
        if weight_total else None,
    )
    if not weight_total:
        out.note = "no weighted grade items found"
        return out
    notes = []
    if missing:
        notes.append("some items had no published weight; remaining weight split equally")
    if unknown_category:
        notes.append("a category had no published weight; treated as 100%")
    out.note = "; ".join(notes) or "weights taken from SCELE"
    if target is not None:
        out.target = float(target)
        if remaining <= 0:
            out.achievable = earned / weight_total * 100 >= target
            out.note += "; everything is graded already"
        else:
            need = (target / 100 * weight_total - earned) / remaining * 100
            out.needed_percent_on_remaining = round(max(need, 0.0), 2)
            out.achievable = need <= 100
    return out


def grade_summary(s: SceleSession, course_id: str, target: float | None = None) -> GradeSummary:
    return summarize_grades(course_id, grades(s, course_id), target)


def deadlines(s: SceleSession, days: int = 14, limit: int = 25) -> list[Deadline]:
    """Return upcoming deadlines across all courses within N days."""
    now = int(time.time())
    data = s.ws("core_calendar_get_action_events_by_timesort",
                timesortfrom=now - 3600, timesortto=now + int(days) * 86400,
                limitnum=min(max(int(limit), 1), 50)) or {}
    out = []
    for e in data.get("events") or []:
        c = e.get("course") or {}
        out.append(Deadline(
            name=clean_html(e.get("name")),
            course=c.get("shortname") or c.get("fullname") or "",
            course_id=str(c.get("id") or ""),
            when=wib(e.get("timesort")),
            due_in=until(e.get("timesort")),
            type=e.get("normalisedeventtypetext") or (e.get("action") or {}).get("name") or "",
            url=e.get("url") or "",
        ))
    return out


def _month_range(start: int, end: int) -> list[tuple[int, int]]:
    """(year, month) pairs covering the window [start, end] (epoch seconds)."""
    lo = time.gmtime(start)
    hi = time.gmtime(end)
    y, m = lo.tm_year, lo.tm_mon
    months = []
    while (y, m) <= (hi.tm_year, hi.tm_mon):
        months.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return months


def calendar(s: SceleSession, days_back: int = 7, days_ahead: int = 30) -> list[CalendarEvent]:
    """Return calendar events from N days back to M days ahead (all event types)."""
    now = int(time.time())
    start, end = now - int(days_back) * 86400, now + int(days_ahead) * 86400
    seen: set[str] = set()
    out: list[CalendarEvent] = []
    for year, month in _month_range(start, end):
        view = s.ws("core_calendar_get_calendar_monthly_view", year=year, month=month,
                    courseid=1, categoryid=0, includenavigation=0, mini=1) or {}
        for week in view.get("weeks") or []:
            for day in week.get("days") or []:
                for e in day.get("events") or []:
                    ts = e.get("timesort") or e.get("timestart") or 0
                    eid = str(e.get("id"))
                    if eid in seen or not (start <= ts <= end):
                        continue
                    seen.add(eid)
                    out.append(CalendarEvent(
                        id=eid,
                        name=clean_html(e.get("name")),
                        when=wib(ts),
                        type=e.get("normalisedeventtypetext") or e.get("eventtype") or "",
                        course_id=str((e.get("course") or {}).get("id")
                                      or e.get("courseid") or ""),
                        description=clean_html(e.get("description"), 400),
                        description_html=e.get("description") or "",
                    ))
    out.sort(key=lambda e: e.when)
    return out


def notifications(s: SceleSession, limit: int = 20) -> list[Notification]:
    """Return the user's recent SCELE notifications (popup/notification feed)."""
    data = s.ws("message_popup_get_popup_notifications", useridto=s.userid(),
                newestfirst=1, limit=min(max(int(limit), 1), 50), offset=0) or {}
    out = []
    for n in data.get("notifications") or []:
        out.append(Notification(
            id=str(n.get("id")),
            subject=clean_html(n.get("subject")),
            sender=n.get("component") or "",
            time=wib(n.get("timecreated")),
            text=clean_html(n.get("fullmessagehtml") or n.get("smallmessage")
                            or n.get("text"), 400),
            read=bool(n.get("read")),
            text_html=n.get("fullmessagehtml") or "",
        ))
    return out


def people(s: SceleSession, course_id: str) -> list[Person]:
    """Return the people enrolled in a course."""
    data = s.ws("core_enrol_get_enrolled_users", courseid=int(course_id)) or []
    return [
        Person(
            id=str(u.get("id")),
            name=clean_html(u.get("fullname")),
            roles=[r.get("shortname") for r in (u.get("roles") or []) if r.get("shortname")],
            email=u.get("email") or "",
            groups=[g.get("name") for g in (u.get("groups") or []) if g.get("name")],
        )
        for u in data
    ]


def course_updates(s: SceleSession, course_id: str, since_days: int = 7) -> dict:
    """Return activities created/updated in a course in the last N days."""
    since = int(time.time() - int(since_days) * 86400)
    data = s.ws("core_course_get_updates_since", courseid=int(course_id), since=since) or {}
    items = []
    for inst in data.get("instances") or []:
        changed = sorted({u.get("name") for u in inst.get("updates") or [] if u.get("name")})
        items.append({"cmid": inst.get("id"), "module": inst.get("contextlevel"),
                      "changed": changed})
    return {"course_id": str(course_id), "since_days": int(since_days), "updated": items}


def _cmid_from_url(url: str) -> str:
    m = re.search(r"[?&]id=(\d+)", url or "")
    return m.group(1) if m else ""


def today(s: SceleSession, days: int = 3, limit: int = 25) -> Digest:
    upcoming = deadlines(s, days, limit)
    pending: list[dict] = []
    for d in upcoming:
        cmid = _cmid_from_url(d.url)
        if not cmid or "/mod/assign/" not in d.url:
            continue
        try:
            state = assignment(s, cmid).fields.get("Submission status", "")
        except RequestFailedError:
            continue
        if state != "SUBMITTED":
            pending.append({"name": d.name, "course": d.course, "when": d.when,
                            "due_in": d.due_in, "cmid": cmid, "status": state or "unknown"})
    unread = [n for n in notifications(s, 20) if not n.read]
    return Digest(window_days=int(days), deadlines=upcoming, pending=pending,
                  unread_notifications=unread)


def quizzes(s: SceleSession, course_id: str) -> list[QuizInfo]:
    data = s.ws("mod_quiz_get_quizzes_by_courses", courseids=[int(course_id)]) or {}
    now = time.time()
    out: list[QuizInfo] = []
    for q in data.get("quizzes") or []:
        opens, closes = q.get("timeopen") or 0, q.get("timeclose") or 0
        if opens and now < opens:
            status = "not open yet"
        elif closes and now > closes:
            status = "closed"
        else:
            status = "open"
        used, best = None, ""
        try:
            att = s.ws("mod_quiz_get_user_attempts", quizid=q["id"], userid=s.userid(),
                       status="all", includepreviews=0) or {}
            used = len(att.get("attempts") or [])
            bg = s.ws("mod_quiz_get_user_best_grade", quizid=q["id"], userid=s.userid()) or {}
            if bg.get("hasgrade"):
                best = f"{bg.get('grade'):g}"
                if q.get("grade") is not None:
                    best += f" / {q['grade']:g}"
        except RequestFailedError:
            pass
        out.append(QuizInfo(
            id=str(q.get("id")), cmid=str(q.get("coursemodule")), course_id=str(course_id),
            name=clean_html(q.get("name")), status=status, opens=wib(opens),
            closes=wib(closes), closes_in=until(closes) if closes else "",
            time_limit=duration(q.get("timelimit")),
            attempts_allowed=q.get("attempts"), attempts_used=used, best_grade=best,
        ))
    out.sort(key=lambda x: x.closes or "9999")
    return out


def _snippet(text: str, terms: list[str], width: int = 90) -> str:
    flat = " ".join((text or "").split())
    low = flat.lower()
    pos = min((low.find(t) for t in terms if t in low), default=-1)
    if pos < 0:
        return flat[:width]
    start = max(pos - width // 3, 0)
    return ("…" if start else "") + flat[start:start + width]


def search(s: SceleSession, query: str, course_id: str | None = None,
           with_forums: bool = False) -> list[SearchHit]:
    terms = query.lower().split()
    if not terms:
        raise RequestFailedError("empty search query")
    if course_id:
        targets = [(str(course_id), str(course_id))]
    else:
        targets = [(c.id, c.shortname or c.id) for c in my_courses(s)]

    def matches(*parts: str) -> bool:
        blob = " ".join(parts).lower()
        return all(t in blob for t in terms)

    hits: list[SearchHit] = []
    for cid, label in targets:
        try:
            for sec in course(s, cid):
                for a in sec.activities:
                    if a.type != "assign" and matches(a.name, sec.name):
                        hits.append(SearchHit(kind=a.type, course=label, name=a.name,
                                              snippet=sec.name, id=a.cmid, url=a.url))
            for a in assignments(s, cid):
                if matches(a.name, a.instructions):
                    hits.append(SearchHit(kind="assignment", course=label, name=a.name,
                                          snippet=_snippet(a.instructions or a.name, terms),
                                          id=a.cmid, url=f"{s.base}/mod/assign/view.php?id={a.cmid}"))
            if with_forums:
                for f in forums(s, cid):
                    for d in forum(s, f.cmid, 50):
                        if matches(d.name):
                            hits.append(SearchHit(kind="discussion", course=label, name=d.name,
                                                  snippet=f"{f.name} · {d.author}", id=d.id,
                                                  url=d.url))
        except RequestFailedError:
            continue
    return hits


def since(s: SceleSession, seconds: int) -> list[Change]:
    cutoff = int(time.time()) - int(seconds)
    out: list[Change] = []
    for c in my_courses(s):
        try:
            data = s.ws("core_course_get_updates_since", courseid=int(c.id), since=cutoff) or {}
            instances = data.get("instances") or []
            if not instances:
                continue
            known = {a.cmid: a for sec in course(s, c.id) for a in sec.activities}
        except RequestFailedError:
            continue
        for inst in instances:
            cmid = str(inst.get("id"))
            act = known.get(cmid)
            changed = sorted({u.get("name") for u in inst.get("updates") or [] if u.get("name")})
            out.append(Change(kind="update", course=c.shortname or c.id,
                              name=act.name if act else f"activity {cmid}",
                              detail=", ".join(changed), url=act.url if act else ""))
    for n in notifications(s, 50):
        stamp = parse_wib(n.time)
        if stamp is not None and stamp >= cutoff - 59:
            out.append(Change(kind="notification", course=n.sender, name=n.subject,
                              detail=n.text[:200]))
    return out


# ---------------------------------------------------------------- writes

def enrol(s: SceleSession, course_id: str, instance_id: str | None = None, key: str = "") -> bool:
    """Self-enrol into a course; returns True on success."""
    params = {"courseid": int(course_id)}
    if key:
        params["password"] = key
    if instance_id:
        params["instanceid"] = int(instance_id)
    resp = s.ws("enrol_self_enrol_user", **params) or {}
    return bool(resp.get("status"))


def forum_subscribe(s: SceleSession, forum_id: str, discussion_id: str | None = None,
                    state: bool = True) -> bool:
    """Subscribe to (or unsubscribe from) a forum. Forum-level only."""
    fid = _forum_instance_id(s, int(forum_id))
    resp = s.ws("mod_forum_set_subscription_state", forumid=fid,
                targetstate=1 if state else 0) or {}
    return bool(resp.get("subscribed", state)) if isinstance(resp, dict) else True


def forum_post(s: SceleSession, forum_id: str, subject: str, message: str) -> str:
    """Start a new discussion in a forum; returns the new discussion URL."""
    fid = _forum_instance_id(s, int(forum_id))
    resp = s.ws("mod_forum_add_discussion", forumid=fid, subject=subject,
                message=message) or {}
    did = resp.get("discussionid")
    return _discussion_url(s, did) if did else ""


def forum_reply(s: SceleSession, post_id: str, message: str, subject: str = "") -> str:
    """Reply to a forum post; returns the discussion URL when known."""
    params = {"postid": int(post_id), "message": message}
    if subject:
        params["subject"] = subject
    resp = s.ws("mod_forum_add_discussion_post", **params) or {}
    post = resp.get("post") if isinstance(resp.get("post"), dict) else {}
    did = post.get("discussionid")
    return _discussion_url(s, did) if did else ""


def submit_text(s: SceleSession, ref: str, text: str, final: bool = True,
                by_cmid: bool = False) -> dict:
    """Save online text to an assignment; optionally submit for grading."""
    info = assignment_detail(s, ref, by_cmid)
    assignid = int(info.id)
    save = s.ws("mod_assign_save_submission", assignmentid=assignid,
                plugindata={"onlinetext_editor": {"text": text, "format": 1, "itemid": 0}})
    warnings = (save or [])
    result = {"ok": not warnings, "stage": "saved", "assignment_id": info.id,
              "chars": len(text), "warnings": warnings}
    if final and not warnings:
        result.update(_submit_for_grading(s, assignid))
    return result


def submit_file(s: SceleSession, ref: str, file_path: str, final: bool = True,
                by_cmid: bool = False) -> dict:
    """Upload a local file to an assignment; optionally submit for grading."""
    path = os.path.abspath(file_path)
    if not os.path.isfile(path):
        raise RequestFailedError(f"not a file: {file_path}")
    info = assignment_detail(s, ref, by_cmid)
    assignid = int(info.id)
    draft = s.ws("core_files_get_unused_draft_itemid") or {}
    itemid = draft.get("itemid") if isinstance(draft, dict) else draft
    with open(path, "rb") as fh:
        up = post_same_origin(
            s.http, s.base, f"{s.base}/webservice/upload.php",
            data={"token": s.token, "filearea": "draft", "itemid": str(itemid)},
            files={"file_1": (os.path.basename(path), fh)},
            timeout=120,
        )
    up.raise_for_status()
    uploaded = up.json()
    if isinstance(uploaded, dict) and uploaded.get("error"):
        raise RequestFailedError(f"upload rejected: {uploaded['error']}")
    save = s.ws("mod_assign_save_submission", assignmentid=assignid,
                plugindata={"files_filemanager": int(itemid)})
    warnings = (save or [])
    result = {"ok": not warnings, "stage": "file saved", "assignment_id": info.id,
              "file": os.path.basename(path), "warnings": warnings}
    if final and not warnings:
        result.update(_submit_for_grading(s, assignid))
    return result


def submit_preview(s: SceleSession, ref: str, text: str | None = None,
                   file_path: str | None = None, by_cmid: bool = False) -> dict:
    info = assignment_detail(s, ref, by_cmid)
    status = assignment(s, info.cmid)
    now = time.time()
    due, cutoff = parse_wib(info.due), parse_wib(info.cutoff)
    existing = status.fields.get("Submission status", "")
    had_content = bool(status.files or status.fields.get("Online text"))
    if file_path:
        path = os.path.abspath(file_path)
        payload = {"type": "file", "name": os.path.basename(path),
                   "bytes": os.path.getsize(path) if os.path.isfile(path) else None}
    else:
        payload = {"type": "text", "chars": len(text or "")}
    return {
        "assignment": info.name, "assignment_id": info.id, "cmid": info.cmid,
        "due": info.due, "due_in": info.due_in,
        "overdue": bool(due and now > due),
        "past_cutoff": bool(cutoff and now > cutoff),
        "allow_late": info.allow_late,
        "existing_status": existing,
        "existing_files": [f["name"] for f in status.files],
        "will_replace": had_content,
        "payload": payload,
    }


def _submit_for_grading(s: SceleSession, assignid: int) -> dict:
    resp = s.ws("mod_assign_submit_for_grading", assignmentid=assignid,
                acceptsubmissionstatement=1)
    warnings = resp or []
    return {"stage": "submitted for grading" if not warnings else "draft kept",
            "final_submit": "ok" if not warnings else warnings}


# ---------------------------------------------------------------- downloads

def download(
    s: SceleSession,
    url_or_cmid: str,
    out_dir: Path,
    progress: Callable[[int, int | None], None] | None = None,
    overwrite: bool = False,
) -> Path:
    """Download a pluginfile URL (or a resource cmid) to out_dir.

    The file name is chosen by whoever uploaded the file, so an existing file is
    never replaced unless `overwrite` is set.
    """
    url = file_url(s, str(url_or_cmid))
    resp = open_file(s, url)
    disp = resp.headers.get("content-disposition", "")
    fname = ""
    if "filename=" in disp:
        fname = disp.split("filename=", 1)[1].strip('"; ')
    fname = fname or url.split("?", 1)[0].rstrip("/").rsplit("/", 1)[-1] or "download"
    fname = os.path.basename(fname.replace("\\", "/")) or "download"
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = (out_dir / fname).resolve()
    if dest.parent != out_dir.resolve():
        raise RequestFailedError(f"refusing path-traversing filename: {fname!r}")
    if not overwrite and os.path.lexists(dest):
        resp.close()
        raise RequestFailedError(f"{dest.name} already exists in {out_dir}; use --force to overwrite")
    total_header = resp.headers.get("content-length")
    try:
        total = int(total_header) if total_header else None
    except (TypeError, ValueError):
        total = None
    downloaded = 0
    if progress:
        progress(downloaded, total)
    created = False
    try:
        try:
            fh = open(dest, "wb" if overwrite else "xb")
        except FileExistsError:
            raise RequestFailedError(
                f"{dest.name} already exists in {out_dir}; use --force to overwrite") from None
        created = True
        with fh:
            for chunk in resp.iter_content(8192):
                if not chunk:
                    continue
                fh.write(chunk)
                downloaded += len(chunk)
                if progress:
                    progress(downloaded, total)
    except BaseException:
        if created and not overwrite:
            dest.unlink(missing_ok=True)
        raise
    finally:
        resp.close()
    return dest


def file_url(s: SceleSession, url_or_cmid: str) -> str:
    """Token-bearing download URL for a resource cmid or a SCELE file URL."""
    if url_or_cmid.isdigit():
        return _cmid_fileurl(s, url_or_cmid)
    return s.pluginfile_url(url_or_cmid)


def open_file(s: SceleSession, url: str, max_hops: int = 5):
    """Streaming GET of a token-bearing URL, following redirects only within SCELE."""
    params: dict | None = {"forcedownload": "1"}
    for _ in range(max_hops + 1):
        resp = s.http.get(url, params=params, stream=True, timeout=120,
                          allow_redirects=False)
        if resp.is_redirect or resp.status_code in (301, 302, 303, 307, 308):
            location = resp.headers.get("location", "")
            resp.close()
            url = urljoin(url, location)
            if not s.same_origin(url):
                raise RequestFailedError("refusing to follow redirect to a non-SCELE host")
            params = None
            continue
        try:
            resp.raise_for_status()
        except requests.HTTPError as e:
            status = getattr(e.response, "status_code", "error")
            resp.close()
            raise RequestFailedError(f"download failed: HTTP {status}") from None
        return resp
    raise RequestFailedError("too many redirects")


def _cmid_fileurl(s: SceleSession, cmid: str) -> str:
    cm = _course_module(s, cmid)
    contents = s.ws("core_course_get_contents", courseid=int(cm["course"]),
                    options=[{"name": "cmid", "value": int(cmid)}]) or []
    for sec in contents:
        for m in sec.get("modules") or []:
            if str(m.get("id")) == str(cmid):
                for f in m.get("contents") or []:
                    if f.get("fileurl"):
                        return s.pluginfile_url(f["fileurl"])
    raise RequestFailedError(f"no downloadable file on module {cmid}")
