"""`scele doctor`: one report of everything that commonly breaks a setup."""

import os

import requests

from . import __version__, config, update, watch
from .session import SceleSession


def _check(name: str, ok: bool, detail: str, required: bool = True) -> dict:
    return {"name": name, "ok": ok, "detail": detail, "required": required}


def run(session: SceleSession | None = None, timeout: int = 8) -> dict:
    """Run every check; never raises. `ok` is false when a required check fails."""
    checks = [
        _check("version", True, __version__, required=False),
        _check("install method", True, update.detect_method(), required=False),
        _check("profile", True, config.profile() or "default", required=False),
    ]

    cfg = config.CONFIG_DIR
    checks.append(_check("config dir", cfg.exists() and os.access(cfg, os.W_OK),
                         str(cfg) if cfg.exists() else f"{cfg} (not created yet)",
                         required=False))

    base = config.base_url()
    reachable = False
    try:
        resp = requests.get(base, timeout=timeout, allow_redirects=True)
        reachable = resp.status_code < 500
        checks.append(_check("SCELE reachable", reachable, f"{base} -> HTTP {resp.status_code}"))
    except requests.RequestException as e:
        checks.append(_check("SCELE reachable", False, f"{base}: {type(e).__name__}"))

    stored = config.load_token()
    checks.append(_check("token stored", bool(stored),
                         "yes" if stored else "run `scele login`"))
    if stored and reachable:
        s = session or SceleSession()
        try:
            info = s.site_info(refresh=True)
            checks.append(_check("token valid", True, f"signed in as {info.get('fullname')}"))
        except Exception as e:  # noqa: BLE001 - report, never crash
            checks.append(_check("token valid", False, f"{type(e).__name__}: {e}"))
        age = config.token_status().get("age_days")
        checks.append(_check("token age", True, f"{age} days", required=False))

    skills = [str(p) for p in update.skill_dirs()]
    checks.append(_check("agent skill", bool(skills),
                         ", ".join(skills) or "not installed (run `scele skill`)",
                         required=False))
    try:
        running = len(watch.listing())
    except Exception:  # noqa: BLE001
        running = 0
    checks.append(_check("watches running", True, str(running), required=False))

    return {"ok": all(c["ok"] for c in checks if c["required"]), "checks": checks}
