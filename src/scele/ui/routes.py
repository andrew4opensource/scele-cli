"""The `/api` table: validate input, call `scele.api`, shape JSON."""

import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import unquote, urlsplit

from .. import __version__, aliases, api, config, ical
from ..auth import mint_token
from ..session import RequestFailedError, SceleSession

MAX_UPLOAD = 200 * 1024 * 1024
INLINE_TYPES = {"image/png", "image/jpeg", "image/gif", "image/webp"}


class BadRequest(ValueError):
    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


@dataclass
class Request:
    params: dict[str, str]
    query: dict[str, str]
    body: dict = field(default_factory=dict)
    headers: object = None
    upload: Path | None = None
    _session: SceleSession | None = None

    @property
    def s(self) -> SceleSession:
        if self._session is None:
            self._session = SceleSession()
        return self._session

    def id(self, name: str = "id") -> str:
        return self.params[name]

    def number(self, name: str, default: int, low: int, high: int) -> int:
        raw = self.query.get(name)
        if raw in (None, ""):
            return default
        try:
            value = int(raw)
        except ValueError:
            raise BadRequest(f"{name} must be a whole number") from None
        return min(max(value, low), high)

    def text(self, name: str, required: bool = True, limit: int = 100_000) -> str:
        value = self.body.get(name, "")
        if not isinstance(value, str):
            raise BadRequest(f"{name} must be text")
        if required and not value.strip():
            raise BadRequest(f"{name} is required")
        if len(value) > limit:
            raise BadRequest(f"{name} is too long")
        return value


@dataclass
class FileReply:
    response: object
    filename: str
    content_type: str
    inline: bool


@dataclass
class RawReply:
    body: bytes
    content_type: str
    filename: str


ROUTES: list[tuple] = []


def route(method: str, pattern: str, *, auth: bool = True, upload: bool = False):
    regex = re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>\\d+)", pattern) + "$")

    def register(fn):
        ROUTES.append((method, regex, fn, auth, upload))
        return fn
    return register


def match(method: str, path: str):
    for m, regex, fn, auth, upload in ROUTES:
        found = regex.match(path)
        if found and m == method:
            return fn, found.groupdict(), auth, upload
    return None


def as_json(items):
    if isinstance(items, list):
        return [as_json(i) for i in items]
    if hasattr(items, "to_dict"):
        return items.to_dict(html=True)
    return items


def text_to_html(text: str) -> str:
    """Moodle reads outgoing messages as HTML; the UI only collects plain text."""
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return escaped.replace("\r\n", "\n").replace("\n", "<br>")


# ---------------------------------------------------------------- account

@route("GET", "/api/me", auth=False)
def me(req: Request):
    base = {"profile": config.profile() or "default", "base_url": config.base_url(),
            "version": __version__}
    if not config.load_token():
        return {**base, "authenticated": False}
    info = req.s.site_info()
    return {**base, "authenticated": True, "user": info.get("fullname") or "",
            "username": info.get("username") or "", "userid": info.get("userid")}


@route("POST", "/api/login", auth=False)
def login(req: Request):
    username = req.text("username", limit=200).strip()
    password = req.text("password", limit=500)
    info = mint_token(username, password)
    return {"ok": True, "user": info.get("fullname") or username}


@route("POST", "/api/logout", auth=False)
def logout(req: Request):
    config.clear_auth()
    return {"ok": True}


# ---------------------------------------------------------------- reads

@route("GET", "/api/announcements")
def announcements(req):
    return as_json(api.announcements(req.s))


@route("GET", "/api/courses")
def courses(req):
    return as_json(api.my_courses(req.s))


@route("GET", "/api/courses/{id}")
def course_detail(req):
    detail = as_json(api.course_detail(req.s, req.id()))
    detail["enrolled"] = any(c.id == req.id() for c in api.my_courses(req.s))
    return detail


@route("GET", "/api/courses/{id}/contents")
def course_contents(req):
    return as_json(api.course(req.s, req.id()))


@route("GET", "/api/courses/{id}/resources")
def course_resources(req):
    return as_json(api.resources(req.s, req.id()))


@route("GET", "/api/courses/{id}/forums")
def course_forums(req):
    return as_json(api.forums(req.s, req.id()))


@route("GET", "/api/courses/{id}/assignments")
def course_assignments(req):
    return as_json(api.assignments(req.s, req.id()))


@route("GET", "/api/courses/{id}/quizzes")
def course_quizzes(req):
    return as_json(api.quizzes(req.s, req.id()))


@route("GET", "/api/courses/{id}/people")
def course_people(req):
    return as_json(api.people(req.s, req.id()))


@route("GET", "/api/courses/{id}/updates")
def course_updates(req):
    return api.course_updates(req.s, req.id(), req.number("days", 7, 1, 365))


@route("GET", "/api/courses/{id}/grades")
def course_grades(req):
    target = req.query.get("target")
    if target:
        try:
            target = float(target)
        except ValueError:
            raise BadRequest("target must be a number") from None
        if not 0 <= target <= 100:
            raise BadRequest("target must be between 0 and 100")
    items = api.grades(req.s, req.id())
    summary = api.summarize_grades(req.id(), items, target if target != "" else None)
    return {"items": as_json(items), "summary": as_json(summary)}


@route("GET", "/api/forums/{id}")
def forum(req):
    return as_json(api.forum(req.s, req.id(), req.number("limit", 50, 1, 100)))


@route("GET", "/api/threads/{id}")
def thread(req):
    return as_json(api.thread(req.s, req.id()))


@route("GET", "/api/assignments/{id}")
def assignment(req):
    info = api.assignment_detail(req.s, req.id(), by_cmid=True)
    return {"info": as_json(info), "status": as_json(api.assignment(req.s, req.id()))}


@route("GET", "/api/assignments/{id}/preview")
def assignment_preview(req):
    preview = api.submit_preview(req.s, req.id(), text="", by_cmid=True)
    if req.query.get("type") == "file":
        preview["payload"] = {"type": "file", "name": req.query.get("name", ""),
                              "bytes": req.number("bytes", 0, 0, MAX_UPLOAD)}
    else:
        preview["payload"] = {"type": "text", "chars": req.number("chars", 0, 0, 10**7)}
    return preview


@route("GET", "/api/deadlines")
def deadlines(req):
    return as_json(api.deadlines(req.s, req.number("days", 14, 1, 365), req.number("limit", 50, 1, 50)))


def _calendar(req):
    return api.calendar(req.s, req.number("back", 7, 0, 400), req.number("ahead", 30, 0, 400))


@route("GET", "/api/calendar")
def calendar(req):
    return as_json(_calendar(req))


@route("GET", "/api/calendar.ics")
def calendar_ics(req):
    return RawReply(ical.build(_calendar(req)).encode("utf-8"),
                    "text/calendar; charset=utf-8", "scele.ics")


@route("GET", "/api/today")
def today(req):
    return as_json(api.today(req.s, req.number("days", 3, 1, 60)))


@route("GET", "/api/since")
def since(req):
    return as_json(api.since(req.s, req.number("hours", 48, 1, 24 * 90) * 3600))


@route("GET", "/api/notifications")
def notifications(req):
    return as_json(api.notifications(req.s, req.number("limit", 30, 1, 50)))


@route("GET", "/api/categories")
def categories(req):
    parent = req.query.get("parent")
    if parent and not parent.isdigit():
        raise BadRequest("parent must be a category id")
    return as_json(api.categories(req.s, parent or None))


@route("GET", "/api/categories/{id}/courses")
def category_courses(req):
    return as_json(api.courses_in_category(req.s, req.id()))


@route("GET", "/api/search")
def search(req):
    query = req.query.get("q", "").strip()
    if not query:
        raise BadRequest("q is required")
    course = req.query.get("course")
    if course and not course.isdigit():
        raise BadRequest("course must be a course id")
    return as_json(api.search(req.s, query, course or None, req.query.get("forums") == "1"))


@route("GET", "/api/file")
def file(req):
    cmid, url = req.query.get("cmid", ""), req.query.get("url", "")
    if cmid.isdigit():
        target = api.file_url(req.s, cmid)
    elif url.startswith(("http://", "https://")) and "/pluginfile.php/" in urlsplit(url).path:
        target = api.file_url(req.s, url)
    else:
        raise BadRequest("give a file url or a resource cmid")
    _require_pluginfile(req.s, target)
    response = api.open_file(req.s, target)
    name = unquote(urlsplit(target).path.rstrip("/").rsplit("/", 1)[-1]) or "download"
    ctype = response.headers.get("content-type", "").split(";")[0].strip().lower()
    return FileReply(response, name, ctype or "application/octet-stream", ctype in INLINE_TYPES)


def _require_pluginfile(s: SceleSession, url: str) -> None:
    """The token rides on this URL, so only the file endpoint may be requested."""
    path = urlsplit(url).path
    root = urlsplit(s.base).path.rstrip("/")
    allowed = (f"{root}/webservice/pluginfile.php/", f"{root}/pluginfile.php/")
    if not path.startswith(allowed) or ".." in unquote(path).split("/"):
        raise BadRequest("only SCELE file links can be opened here")


# ---------------------------------------------------------------- aliases

@route("GET", "/api/aliases", auth=False)
def alias_list(req):
    return aliases.load()


@route("PUT", "/api/aliases", auth=False)
def alias_set(req):
    try:
        aliases.set_alias(req.text("name", limit=60).strip(), req.text("course_id", limit=20))
    except aliases.AliasError as e:
        raise BadRequest(str(e)) from None
    return aliases.load()


@route("DELETE", "/api/aliases", auth=False)
def alias_remove(req):
    try:
        aliases.remove(req.query.get("name", ""))
    except aliases.AliasError as e:
        raise BadRequest(str(e), 404) from None
    return aliases.load()


# ---------------------------------------------------------------- writes

@route("POST", "/api/courses/{id}/enrol")
def enrol(req):
    if not api.enrol(req.s, req.id(), key=req.text("key", required=False, limit=200)):
        raise RequestFailedError("SCELE did not enrol you; check the enrolment key")
    return {"ok": True}


@route("POST", "/api/forums/{id}/subscription")
def subscription(req):
    wanted = req.body.get("subscribed")
    if not isinstance(wanted, bool):
        raise BadRequest("subscribed must be true or false")
    return {"ok": True, "subscribed": api.forum_subscribe(req.s, req.id(), state=wanted)}


@route("POST", "/api/forums/{id}/discussions")
def discussion_create(req):
    url = api.forum_post(req.s, req.id(), req.text("subject", limit=255).strip(),
                         text_to_html(req.text("message")))
    return {"ok": True, "url": url}


@route("POST", "/api/posts/{id}/replies")
def reply_create(req):
    url = api.forum_reply(req.s, req.id(), text_to_html(req.text("message")),
                          req.text("subject", required=False, limit=255))
    return {"ok": True, "url": url}


def _upload_name(headers) -> str:
    raw = unquote(headers.get("X-Filename", ""))
    name = raw.replace("\\", "/").rsplit("/", 1)[-1]
    name = "".join(ch for ch in name if ch.isprintable() and ch not in '<>:"|?*').strip(" .")
    if not name or len(name.encode("utf-8")) > 200:
        raise BadRequest("missing or invalid file name")
    return name


def _submission_result(result: dict) -> dict:
    """Moodle reports rejected saves as warnings on an otherwise successful call."""
    if result.get("warnings") or result.get("final_submit", "ok") != "ok":
        notes = result.get("warnings") or result.get("final_submit")
        messages = [w.get("message") or w.get("item") or "" for w in notes if isinstance(w, dict)]
        raise RequestFailedError("SCELE rejected the submission: " +
                                 ("; ".join(m for m in messages if m) or "see SCELE for details"))
    return result


@route("POST", "/api/assignments/{id}/submission", upload=True)
def submission(req):
    if req.upload is None:
        text = req.text("text")
        final = req.body.get("final") is True
        return _submission_result(api.submit_text(req.s, req.id(), text_to_html(text), final, by_cmid=True))
    name = _upload_name(req.headers)
    final = req.query.get("final") == "1"
    with tempfile.TemporaryDirectory(prefix="scele-upload-") as tmp:
        target = Path(tmp) / name
        shutil.move(str(req.upload), str(target))
        return _submission_result(api.submit_file(req.s, req.id(), str(target), final, by_cmid=True))
