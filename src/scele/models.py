"""Plain dataclasses for SCELE entities returned by the web-service API."""

from dataclasses import asdict, dataclass, field


def _public(value):
    if isinstance(value, dict):
        return {k: _public(v) for k, v in value.items() if not str(k).endswith("_html")}
    if isinstance(value, list):
        return [_public(v) for v in value]
    return value


class Model:
    def to_dict(self, html: bool = False) -> dict:
        """`*_html` fields carry raw Moodle HTML for the web UI and stay out of CLI output."""
        data = asdict(self)
        return data if html else _public(data)


@dataclass
class Course(Model):
    id: str
    name: str
    url: str
    category: str = ""
    shortname: str = ""
    progress: float | None = None


@dataclass
class Category(Model):
    id: str
    name: str
    url: str
    course_count: int | None = None


@dataclass
class Activity(Model):
    cmid: str
    type: str
    name: str
    url: str
    section: str = ""


@dataclass
class Section(Model):
    name: str
    summary: str
    activities: list[Activity] = field(default_factory=list)
    summary_html: str = field(default="", compare=False)


@dataclass
class Resource(Model):
    cmid: str
    name: str
    type: str
    fileurl: str = ""
    filename: str = ""
    filesize: int | None = None
    section: str = ""
    modified: int | None = None
    filepath: str = ""


@dataclass
class Discussion(Model):
    id: str
    name: str
    url: str
    author: str = ""
    replies: int | None = None
    last_post: str = ""
    created: str = ""
    unread: int | None = None


@dataclass
class Post(Model):
    id: str
    author: str
    created: str
    subject: str
    body: str
    parent: str = ""
    depth: int = 0
    body_html: str = field(default="", compare=False)


@dataclass
class AssignmentStatus(Model):
    cmid: str
    name: str
    fields: dict[str, str] = field(default_factory=dict)
    files: list[dict] = field(default_factory=list)
    onlinetext_html: str = field(default="", compare=False)


@dataclass
class AssignmentInfo(Model):
    id: str
    cmid: str
    course_id: str
    name: str
    due: str = ""
    due_in: str = ""
    cutoff: str = ""
    allow_late: bool = False
    grade: str = ""
    instructions: str = ""
    team_submission: bool = False
    max_attempts: int | None = None
    attachments: list[dict] = field(default_factory=list)
    instructions_html: str = field(default="", compare=False)


@dataclass
class Announcement(Model):
    subject: str
    author: str
    date: str
    body: str
    permalink: str = ""
    body_html: str = field(default="", compare=False)


@dataclass
class CourseDetail(Model):
    id: str
    shortname: str
    fullname: str
    category: str = ""
    summary: str = ""
    start: str = ""
    end: str = ""
    teachers: list[dict] = field(default_factory=list)
    summary_html: str = field(default="", compare=False)


@dataclass
class Person(Model):
    id: str
    name: str
    roles: list[str] = field(default_factory=list)
    email: str = ""
    groups: list[str] = field(default_factory=list)


@dataclass
class Grade(Model):
    item: str
    type: str = ""
    grade: str = ""
    range: str = ""
    percentage: str = ""
    feedback: str = ""
    graded: str = ""
    weight: str = ""
    category_id: str = ""
    instance: str = ""
    feedback_html: str = field(default="", compare=False)


@dataclass
class GradeSummary(Model):
    course_id: str
    items_graded: int = 0
    items_total: int = 0
    weight_graded: float = 0.0
    weight_total: float = 0.0
    current_percent: float | None = None
    max_possible_percent: float | None = None
    target: float | None = None
    needed_percent_on_remaining: float | None = None
    achievable: bool | None = None
    note: str = ""


@dataclass
class QuizInfo(Model):
    id: str
    cmid: str
    course_id: str
    name: str
    status: str = ""
    opens: str = ""
    closes: str = ""
    closes_in: str = ""
    time_limit: str = ""
    attempts_allowed: int | None = None
    attempts_used: int | None = None
    best_grade: str = ""


@dataclass
class SearchHit(Model):
    kind: str
    course: str
    name: str
    snippet: str = ""
    id: str = ""
    url: str = ""


@dataclass
class Change(Model):
    kind: str
    course: str
    name: str
    detail: str = ""
    url: str = ""


@dataclass
class Deadline(Model):
    name: str
    course: str = ""
    course_id: str = ""
    when: str = ""
    due_in: str = ""
    type: str = ""
    url: str = ""


@dataclass
class CalendarEvent(Model):
    id: str
    name: str
    when: str = ""
    type: str = ""
    course_id: str = ""
    description: str = ""
    description_html: str = field(default="", compare=False)


@dataclass
class Notification(Model):
    id: str
    subject: str
    sender: str = ""
    time: str = ""
    text: str = ""
    read: bool = False
    text_html: str = field(default="", compare=False)


@dataclass
class Digest(Model):
    window_days: int
    deadlines: list[Deadline] = field(default_factory=list)
    pending: list[dict] = field(default_factory=list)
    unread_notifications: list[Notification] = field(default_factory=list)
