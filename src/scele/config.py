"""Config-directory and token-store locations (cross-platform)."""

import json
import os
import re
import sys
import time
from pathlib import Path

from . import BASE_URL


def _default_config_dir() -> Path:
    """Platform-appropriate config directory for the token store."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming")
        return Path(base) / "scele"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return (Path(xdg) if xdg else Path.home() / ".config") / "scele"


CONFIG_DIR = Path(os.environ["SCELE_CONFIG_DIR"]) if os.environ.get("SCELE_CONFIG_DIR") \
    else _default_config_dir()
TOKEN_PATH = CONFIG_DIR / "token.json"
WATCHES_DIR = CONFIG_DIR / "watches"


def base_url() -> str:
    """Return the SCELE base URL, overridable via SCELE_BASE_URL."""
    return os.environ.get("SCELE_BASE_URL", BASE_URL).rstrip("/")


def ws_service() -> str:
    """Moodle web-service short name to mint tokens against (override for testing)."""
    return os.environ.get("SCELE_WS_SERVICE", "moodle_mobile_app")


def ensure_config_dir() -> Path:
    """Create the config directory if missing and return it."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    return CONFIG_DIR


_PROFILE_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def profile() -> str:
    return os.environ.get("SCELE_PROFILE", "").strip()


def valid_profile(name: str) -> bool:
    return bool(_PROFILE_RE.match(name)) and name not in (".", "..")


def token_path(name: str | None = None) -> Path:
    name = profile() if name is None else name
    if not name or name == "default":
        return TOKEN_PATH
    if not valid_profile(name):
        raise ValueError(f"invalid profile name {name!r}: use letters, digits, '.', '_', '-'")
    return CONFIG_DIR / "profiles" / name / "token.json"


def list_profiles() -> list[str]:
    names = ["default"] if TOKEN_PATH.exists() else []
    base = CONFIG_DIR / "profiles"
    if base.is_dir():
        names += sorted(d.name for d in base.iterdir() if (d / "token.json").exists())
    return names


def private_open(path: Path, mode: str = "w"):
    """Open a text file created owner-only (0600), never briefly world-readable."""
    flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if mode == "a" else os.O_TRUNC)
    fd = os.open(path, flags, 0o600)
    return os.fdopen(fd, mode, encoding="utf-8")


def private_write_text(path: Path, text: str) -> None:
    with private_open(path) as fh:
        fh.write(text)


def save_token(token: str, username: str = "", private_token: str = "") -> None:
    """Persist the minted web-service token (0600). The password is never stored."""
    path = token_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    private_write_text(path, json.dumps({
        "token": token,
        "username": username,
        "private_token": private_token,
        "created_at": time.time(),
    }, indent=2))


def load_token(name: str | None = None) -> dict | None:
    """Load a stored token dict (active profile by default), or None if unusable."""
    path = token_path(name)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    return data if data.get("token") else None


def clear_auth() -> None:
    """Delete the active profile's token file."""
    token_path().unlink(missing_ok=True)


def token_status() -> dict:
    """Masked overview for `scele whoami`; never exposes the raw token."""
    tok = load_token()
    if not tok:
        return {"stored": False, "profile": profile() or "default"}
    return {
        "stored": True,
        "profile": profile() or "default",
        "username": tok.get("username") or None,
        "token_preview": (tok.get("token", "")[:6] + "…") if tok.get("token") else None,
        "age_days": round((time.time() - tok.get("created_at", 0)) / 86400, 1),
    }


def watches_dir() -> Path:
    """Return the directory holding background watch state, creating it if missing."""
    ensure_config_dir()
    WATCHES_DIR.mkdir(exist_ok=True, mode=0o700)
    return WATCHES_DIR
