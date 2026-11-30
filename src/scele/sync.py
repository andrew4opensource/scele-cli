"""Mirror course resources into a local folder, downloading only what is new or changed."""

import json
import re
from pathlib import Path

from . import api
from .models import Course
from .session import NotAuthenticatedError, SceleSession

MANIFEST = ".scele-sync.json"
_UNSAFE = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def safe_name(name: str) -> str:
    return _UNSAFE.sub("_", name or "").strip(" .") or "untitled"


def _load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def sync_course(s: SceleSession, course, dest: Path, manifest: dict,
                dry_run: bool = False) -> list[dict]:
    """Sync one course (a Course model) under dest/<shortname>/<section>/."""
    rows: list[dict] = []
    root = dest / safe_name(course.shortname or course.id)
    for r in api.resources(s, course.id):
        if not r.fileurl or "pluginfile.php" not in r.fileurl:
            continue
        key = f"{course.id}:{r.cmid}:{r.filepath}{r.filename}"
        folder = root / safe_name(r.section)
        for part in r.filepath.split("/"):
            if part:
                folder = folder / safe_name(part)
        prev = manifest.get(key)
        fresh = (prev and prev.get("size") == r.filesize and prev.get("modified") == r.modified
                 and (dest / prev.get("path", "")).is_file())
        row = {"course": course.shortname or course.id, "section": r.section,
               "file": r.filename, "size": r.filesize}
        if fresh:
            rows.append({**row, "status": "unchanged", "path": prev["path"]})
            continue
        status = "updated" if prev else "new"
        if dry_run:
            rows.append({**row, "status": f"would-{status}", "path": ""})
            continue
        try:
            path = api.download(s, r.fileurl, folder)
        except Exception as e:  # noqa: BLE001 - one bad file must not abort the sync
            rows.append({**row, "status": "error", "path": "", "error": str(e)})
            continue
        rel = str(path.resolve().relative_to(dest.resolve()))
        manifest[key] = {"size": r.filesize, "modified": r.modified, "path": rel}
        rows.append({**row, "status": status, "path": rel})
    return rows


def sync(s: SceleSession, course_ids: list[str], dest: Path, dry_run: bool = False) -> dict:
    """Sync the given courses (or all enrolled courses when empty) into dest."""
    enrolled = api.my_courses(s)
    if course_ids:
        wanted = {str(c) for c in course_ids}
        courses = [c for c in enrolled if c.id in wanted]
        known = {c.id for c in courses}
        for missing in wanted - known:
            courses.append(Course(id=missing, name="", url="", shortname=missing))
    else:
        courses = enrolled
    dest.mkdir(parents=True, exist_ok=True)
    manifest_path = dest / MANIFEST
    manifest = _load(manifest_path)
    files: list[dict] = []
    try:
        for c in courses:
            try:
                files.extend(sync_course(s, c, dest, manifest, dry_run))
            except NotAuthenticatedError:
                raise
            except Exception as e:  # noqa: BLE001 - keep going with the other courses
                files.append({"course": c.shortname or c.id, "section": "", "file": "",
                              "size": None, "status": "error", "path": "", "error": str(e)})
    finally:
        if not dry_run:
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2),
                                     encoding="utf-8")
    count = lambda st: sum(1 for f in files if f["status"] == st)  # noqa: E731
    return {
        "ok": count("error") == 0,
        "action": "sync",
        "dest": str(dest),
        "dry_run": dry_run,
        "courses": len(courses),
        "new": count("new") + count("would-new"),
        "updated": count("updated") + count("would-updated"),
        "unchanged": count("unchanged"),
        "errors": count("error"),
        "files": [f for f in files if f["status"] != "unchanged"],
    }
