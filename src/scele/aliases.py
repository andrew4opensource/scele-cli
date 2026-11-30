"""Short names for course ids, stored in ``aliases.json`` next to the token."""

import json
import re

from . import config

_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")


class AliasError(ValueError):
    """An alias name is invalid or does not exist."""


def _path():
    return config.CONFIG_DIR / "aliases.json"


def load() -> dict[str, str]:
    try:
        data = json.loads(_path().read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {str(k): str(v) for k, v in data.items()} if isinstance(data, dict) else {}


def _save(data: dict[str, str]) -> None:
    config.ensure_config_dir()
    _path().write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True),
                       encoding="utf-8")


def set_alias(name: str, course_id: str) -> None:
    if not _NAME_RE.match(name or ""):
        raise AliasError(f"invalid alias {name!r}: start with a letter, then letters, "
                         "digits, '.', '_', '-' (digits-only names would clash with ids)")
    if not str(course_id).isdigit():
        raise AliasError(f"course id must be numeric, got {course_id!r}")
    data = load()
    data[name.lower()] = str(course_id)
    _save(data)


def remove(name: str) -> None:
    data = load()
    if name.lower() not in data:
        raise AliasError(f"no such alias: {name}")
    del data[name.lower()]
    _save(data)


def resolve(name: str) -> str | None:
    return load().get((name or "").lower())
