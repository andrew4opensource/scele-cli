"""A stand-in SCELE with invented data, for development and tests.

    python tests/fake_moodle.py --port 8765
    SCELE_BASE_URL=http://127.0.0.1:8765 SCELE_CONFIG_DIR=/tmp/scele-fake scele ui

Sign in with student / password.
"""

import argparse
import base64
import json
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

TOKEN = "fake-token-0123456789"
USERNAME = "student"
PASSWORD = "password"
DAY = 86400

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)

HOSTILE_HTML = (
    '<p>Hostile sample <img src="x" onerror="window.__pwned=1">'
    '<script>window.__pwned=1</script>'
    '<a href="javascript:window.__pwned=1">click</a>'
    '<iframe src="https://example.com"></iframe>'
    '<form action="https://example.com"><input name="p"></form></p>'
)


class State:
    def __init__(self, base: str):
        self.base = base
        self.calls: list[str] = []
        self.uploads: dict[int, list[str]] = {}
        self.enrolled = {101, 102, 103}
        self.subscribed: set[int] = set()
        now = int(time.time())
        self.now = now
        self.courses = {
            101: ("PBP", "Platform-Based Programming", 11, 64.0),
            102: ("SDA", "Data Structures and Algorithms", 11, 41.0),
            103: ("MATDAS", "Basic Mathematics", 12, 88.0),
            104: ("ADPRO", "Advanced Programming", 11, None),
        }
        self.categories = [(10, "Computer Science", 0, 0), (11, "Odd Term", 10, 3), (12, "General", 10, 1)]
        self.assignments = {
            501: {"id": 501, "cmid": 1003, "course": 101, "name": "Assignment 1: Django Models",
                  "duedate": now + 2 * DAY, "cutoffdate": now + 5 * DAY, "grade": 100,
                  "intro": "<p>Build the <strong>models</strong> for a library app.</p><ul><li>Book</li><li>Author</li></ul>",
                  "introattachments": [{"filename": "brief.pdf", "filesize": 24310,
                                        "fileurl": self.file("brief.pdf")}]},
            502: {"id": 502, "cmid": 2003, "course": 102, "name": "Lab 3: Binary Heaps",
                  "duedate": now + 6 * DAY, "cutoffdate": 0, "grade": 100,
                  "intro": "<p>Implement a binary heap.</p>", "introattachments": []},
        }
        self.submissions: dict[int, dict] = {}
        self.discussions = {
            1: [self.discussion(900, "Welcome to the new semester", "Academic Office",
                                "<p>Classes begin <b>Monday</b>.</p>"
                                f'<p><img src="{self.file("banner.png")}" alt="Banner"></p>'
                                '<p><a href="https://cs.ui.ac.id">Faculty site</a></p>', now - DAY),
                self.discussion(901, "Library opening hours", "Library", HOSTILE_HTML, now - 3 * DAY)],
            601: [self.discussion(910, "Question about Assignment 1", "Dewi Lestari",
                                  "<p>Do we need a Publisher model?</p>", now - 3600)],
            602: [],
        }
        self.posts = {d["discussion"]: [self.post(d["discussion"] * 10, d["name"], d["userfullname"],
                                                  d["message"], d["created"], None)]
                      for ds in self.discussions.values() for d in ds}

    def file(self, name: str) -> str:
        return f"{self.base}/webservice/pluginfile.php/1/mod_resource/content/0/{name}"

    def discussion(self, did, name, author, message, created) -> dict:
        return {"id": did * 10, "discussion": did, "name": name, "subject": name,
                "userfullname": author, "message": message, "created": created,
                "timemodified": created, "numreplies": 0, "numunread": 0}

    def post(self, pid, subject, author, message, created, parent) -> dict:
        return {"id": pid, "subject": subject, "message": message, "timecreated": created,
                "author": {"fullname": author}, "parentid": parent}

    def course(self, cid: int) -> dict:
        short, full, category, progress = self.courses[cid]
        return {"id": cid, "shortname": short, "fullname": full, "category": category,
                "categoryid": category, "categoryname": "Odd Term", "progress": progress,
                "summary": f"<p>{full} for undergraduate students.</p>",
                "startdate": self.now - 30 * DAY, "enddate": self.now + 90 * DAY,
                "contacts": [{"id": 7, "fullname": "Dr. Budi Santoso"}]}

    def module(self, cmid, modname, name, instance=0, files=()) -> dict:
        return {"id": cmid, "modname": modname, "name": name, "instance": instance,
                "url": f"{self.base}/mod/{modname}/view.php?id={cmid}",
                "contents": [{"filename": f, "filesize": 40960, "fileurl": self.file(f),
                              "timemodified": self.now - DAY, "filepath": "/"} for f in files]}

    def contents(self, cid: int) -> list:
        base = (cid - 100) * 1000
        forum = {101: 601, 102: 602}.get(cid)
        general = [self.module(base + 1, "resource", "Syllabus", files=["syllabus.pdf"])]
        if forum:
            general.insert(0, self.module(base + 2, "forum", "Discussion Forum", forum))
        week = [self.module(base + 4, "quiz", "Weekly Quiz", cid * 10),
                self.module(base + 5, "page", "Reading notes")]
        week += [self.module(a["cmid"], "assign", a["name"], a["id"])
                 for a in self.assignments.values() if a["course"] == cid]
        return [
            {"name": "General", "summary": "<p>Start here.</p>", "modules": general},
            {"name": "Week 1", "summary": "<p>Introduction and <em>setup</em>.</p>", "modules": week},
        ]

    def course_module(self, cmid: int) -> dict | None:
        for cid in self.courses:
            for sec in self.contents(cid):
                for m in sec["modules"]:
                    if m["id"] == cmid:
                        return {"id": cmid, "instance": m["instance"], "course": cid,
                                "modname": m["modname"], "name": m["name"], "url": m["url"]}
        return None


class MoodleError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _ids(p: dict, name: str) -> list[int]:
    return [int(v) for k, v in sorted(p.items()) if k.startswith(f"{name}[")]


def call(st: State, fn: str, p: dict):
    st.calls.append(fn)
    now = st.now
    if fn == "core_webservice_get_site_info":
        return {"userid": 42, "username": USERNAME, "fullname": "Sample Student",
                "sitename": "SCELE (fake)"}
    if fn == "core_enrol_get_users_courses":
        return [st.course(c) for c in sorted(st.enrolled)]
    if fn == "core_course_get_courses_by_field":
        field, value = p.get("field"), int(p.get("value", 0))
        ids = [value] if field == "id" else [c for c, v in st.courses.items() if v[2] == value]
        return {"courses": [st.course(c) for c in ids if c in st.courses]}
    if fn == "core_enrol_get_enrolled_users":
        if int(p["courseid"]) not in st.enrolled:
            raise MoodleError("enrolmentrequired", "You are not enrolled in this course")
        return [{"id": 7, "fullname": "Dr. Budi Santoso", "email": "budi@example.test",
                 "roles": [{"shortname": "editingteacher"}]},
                {"id": 42, "fullname": "Sample Student", "roles": [{"shortname": "student"}],
                 "groups": [{"name": "Class A"}]}]
    if fn == "core_course_get_categories":
        parent = p.get("criteria[0][value]")
        return [{"id": i, "name": n, "coursecount": c} for i, n, up, c in st.categories
                if parent is None or up == int(parent)]
    if fn == "core_course_get_contents":
        cid = int(p["courseid"])
        if cid not in st.enrolled:
            raise MoodleError("enrolmentrequired", "You are not enrolled in this course")
        data = st.contents(cid)
        if p.get("options[0][name]") == "cmid":
            want = int(p["options[0][value]"])
            data = [{**s, "modules": [m for m in s["modules"] if m["id"] == want]} for s in data]
        return data
    if fn == "mod_forum_get_forums_by_courses":
        out = []
        for cid in _ids(p, "courseids"):
            if cid == 1:
                out.append({"id": 1, "cmid": 1, "type": "news", "name": "Announcements"})
            elif cid in (101, 102):
                out.append({"id": 600 + cid - 100, "cmid": (cid - 100) * 1000 + 2,
                            "type": "general", "name": "Discussion Forum"})
        return out
    if fn == "mod_forum_get_forum_discussions":
        fid = int(p["forumid"])
        if fid not in st.discussions:
            raise MoodleError("invalidrecord", "Can't find data record in database table forum.")
        return {"discussions": st.discussions[fid]}
    if fn == "mod_forum_get_forum_discussions_paginated":
        raise MoodleError("invalidrecord", "Can't find data record in database table forum.")
    if fn == "mod_forum_get_discussion_posts":
        did = int(p["discussionid"])
        if did not in st.posts:
            raise MoodleError("invalidrecord", "Discussion not found")
        return {"posts": st.posts[did]}
    if fn == "mod_forum_add_discussion":
        fid, did = int(p["forumid"]), 1000 + len(st.posts)
        d = st.discussion(did, p["subject"], "Sample Student", p["message"], int(time.time()))
        st.discussions[fid].insert(0, d)
        st.posts[did] = [st.post(did * 10, p["subject"], "Sample Student", p["message"], d["created"], None)]
        return {"discussionid": did}
    if fn == "mod_forum_add_discussion_post":
        parent = int(p["postid"])
        for did, posts in st.posts.items():
            if any(x["id"] == parent for x in posts):
                post = st.post(parent * 100 + len(posts), p.get("subject", "Re"), "Sample Student",
                               p["message"], int(time.time()), parent)
                posts.append(post)
                return {"post": {"id": post["id"], "discussionid": did}}
        raise MoodleError("invalidrecord", "Post not found")
    if fn == "mod_forum_set_subscription_state":
        fid, on = int(p["forumid"]), p["targetstate"] == "1"
        (st.subscribed.add if on else st.subscribed.discard)(fid)
        return {"subscribed": on}
    if fn == "mod_assign_get_assignments":
        ids = _ids(p, "courseids")
        return {"courses": [{"id": c, "assignments": [a for a in st.assignments.values() if a["course"] == c]}
                            for c in ids]}
    if fn == "core_course_get_course_module":
        cm = st.course_module(int(p["cmid"]))
        if not cm:
            raise MoodleError("invalidrecord", "Course module not found")
        return {"cm": cm}
    if fn == "mod_assign_get_submission_status":
        sub = st.submissions.get(int(p["assignid"]))
        if not sub:
            return {"lastattempt": {"gradingstatus": "notgraded"}}
        plugins = []
        if sub.get("files"):
            plugins.append({"fileareas": [{"files": [{"filename": f, "fileurl": st.file(f)}
                                                     for f in sub["files"]]}]})
        if sub.get("text"):
            plugins.append({"editorfields": [{"name": "onlinetext", "text": sub["text"]}]})
        return {"lastattempt": {"gradingstatus": "notgraded", "submission": {
            "status": sub["status"], "timemodified": sub["modified"], "attemptnumber": 0,
            "plugins": plugins}}}
    if fn == "core_files_get_unused_draft_itemid":
        return {"itemid": 7000 + len(st.uploads)}
    if fn == "mod_assign_save_submission":
        aid = int(p["assignmentid"])
        sub = st.submissions.setdefault(aid, {"files": [], "text": ""})
        sub.update(status="draft", modified=int(time.time()))
        if "plugindata[onlinetext_editor][text]" in p:
            sub["text"] = p["plugindata[onlinetext_editor][text]"]
        if "plugindata[files_filemanager]" in p:
            sub["files"] = st.uploads.get(int(p["plugindata[files_filemanager]"]), [])
        return []
    if fn == "mod_assign_submit_for_grading":
        st.submissions[int(p["assignmentid"])]["status"] = "submitted"
        return []
    if fn == "gradereport_user_get_grade_items":
        items = [("Quizzes", "mod", "85.00", "20.00 %", "85.00 %"),
                 ("Assignment 1", "mod", "90.00", "30.00 %", "90.00 %"),
                 ("Final exam", "mod", "-", "50.00 %", "-"),
                 ("Course total", "course", "44.00", None, "-")]
        return {"usergrades": [{"gradeitems": [
            {"itemname": n, "itemtype": t, "gradeformatted": g, "weightformatted": w,
             "percentageformatted": pc, "grademin": 0, "grademax": 100,
             "feedback": "<p>Good work.</p>" if n == "Assignment 1" else ""}
            for n, t, g, w, pc in items]}]}
    if fn == "core_calendar_get_action_events_by_timesort":
        return {"events": [
            {"name": a["name"] + " is due", "timesort": a["duedate"],
             "course": {"id": a["course"], "shortname": st.courses[a["course"]][0]},
             "normalisedeventtypetext": "Assignment",
             "url": f"{st.base}/mod/assign/view.php?id={a['cmid']}"}
            for a in st.assignments.values()
            if int(p.get("timesortfrom", 0)) <= a["duedate"] <= int(p.get("timesortto", 2**40))]}
    if fn == "core_calendar_get_calendar_monthly_view":
        year, month = int(p["year"]), int(p["month"])
        events = [{"id": a["id"], "name": a["name"] + " is due", "timesort": a["duedate"],
                   "course": {"id": a["course"]}, "normalisedeventtypetext": "Assignment",
                   "description": a["intro"]}
                  for a in st.assignments.values()
                  if time.gmtime(a["duedate"])[:2] == (year, month)]
        return {"weeks": [{"days": [{"events": events}]}]}
    if fn == "message_popup_get_popup_notifications":
        return {"notifications": [
            {"id": 1, "subject": "Assignment 1 posted", "component": "mod_assign",
             "timecreated": now - 7200, "fullmessagehtml": "<p>A new assignment is available.</p>", "read": False},
            {"id": 2, "subject": "Grade released", "component": "mod_quiz",
             "timecreated": now - 2 * DAY, "smallmessage": "Your quiz was graded.", "read": True}]}
    if fn == "core_course_get_updates_since":
        cid = int(p["courseid"])
        return {"instances": [{"contextlevel": "module", "id": 1001, "updates": [{"name": "contentfiles"}]}]
                if cid == 101 else []}
    if fn == "mod_quiz_get_quizzes_by_courses":
        return {"quizzes": [{"id": c * 10, "coursemodule": (c - 100) * 1000 + 4, "name": "Weekly Quiz",
                             "timeopen": now - DAY, "timeclose": now + 3 * DAY, "timelimit": 1800,
                             "attempts": 2, "grade": 10} for c in _ids(p, "courseids")]}
    if fn == "mod_quiz_get_user_attempts":
        return {"attempts": [{"id": 1}]}
    if fn == "mod_quiz_get_user_best_grade":
        return {"hasgrade": True, "grade": 8.5}
    if fn == "enrol_self_enrol_user":
        cid = int(p["courseid"])
        if p.get("password", "") not in ("", "key"):
            return {"status": False}
        st.enrolled.add(cid)
        return {"status": True}
    raise MoodleError("invalidfunction", f"unknown function {fn}")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, body: bytes, ctype: str, status: int = 200, extra: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data):
        self._send(json.dumps(data).encode(), "application/json")

    def do_GET(self):
        url = urlsplit(self.path)
        if not url.path.startswith("/webservice/pluginfile.php/"):
            return self._send(b"not found", "text/plain", 404)
        if parse_qs(url.query).get("token") != [TOKEN]:
            return self._send(b"forbidden", "text/plain", 403)
        name = url.path.rsplit("/", 1)[-1]
        if name.endswith(".png"):
            body, ctype = PNG, "image/png"
        elif name.endswith((".html", ".svg")):
            body, ctype = b"<script>window.__pwned=1</script>", "text/html"
        else:
            body, ctype = f"sample content of {name}\n".encode(), "application/pdf"
        self._send(body, ctype, extra={"Content-Disposition": f'attachment; filename="{name}"'})

    def do_POST(self):
        st: State = self.server.state
        path = urlsplit(self.path).path
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        if path == "/webservice/upload.php":
            item = int(re.search(rb'name="itemid"\r\n\r\n(\d+)', raw).group(1))
            name = re.search(rb'filename="([^"]*)"', raw).group(1).decode()
            st.uploads.setdefault(item, []).append(name)
            return self._json([{"itemid": item, "filename": name}])
        form = {k: v[0] for k, v in parse_qs(raw.decode(), keep_blank_values=True).items()}
        if path == "/login/token.php":
            if (form.get("username"), form.get("password")) == (USERNAME, PASSWORD):
                return self._json({"token": TOKEN})
            return self._json({"error": "Invalid login, please try again", "errorcode": "invalidlogin"})
        if path != "/webservice/rest/server.php":
            return self._send(b"not found", "text/plain", 404)
        if form.get("wstoken") != TOKEN:
            return self._json({"exception": "moodle_exception", "errorcode": "invalidtoken",
                               "message": "Invalid token"})
        try:
            self._json(call(st, form.get("wsfunction", ""), form))
        except MoodleError as e:
            self._json({"exception": "moodle_exception", "errorcode": e.code, "message": str(e)})


def serve(port: int = 0) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.base = f"http://127.0.0.1:{server.server_address[1]}"
    server.state = State(server.base)
    return server


def start() -> ThreadingHTTPServer:
    server = serve()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    srv = serve(ap.parse_args().port)
    print(f"fake SCELE on {srv.base}  ({USERNAME} / {PASSWORD})", flush=True)
    srv.serve_forever()
