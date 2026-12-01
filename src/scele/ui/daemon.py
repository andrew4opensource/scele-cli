"""One background UI server per profile, tracked by a private state file."""

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import requests

from .. import __version__, config
from ..session import RequestFailedError
from . import assets

START_TIMEOUT = 30.0
STOP_TIMEOUT = 10.0


def ui_dir() -> Path:
    config.ensure_config_dir()
    path = config.CONFIG_DIR / "ui"
    path.mkdir(exist_ok=True, mode=0o700)
    return path


def profile_name() -> str:
    return config.profile() or "default"


def state_path(profile: str) -> Path:
    return ui_dir() / f"{profile}.json"


def log_path(profile: str) -> Path:
    return ui_dir() / f"{profile}.log"


def read_state(profile: str) -> dict | None:
    try:
        data = json.loads(state_path(profile).read_text(encoding="utf-8"))
        return data if data.get("port") and data.get("secret") else None
    except (OSError, ValueError, AttributeError):
        return None


def write_state(profile: str, port: int, secret: str) -> None:
    path = state_path(profile)
    staging = path.with_suffix(f".{os.getpid()}.tmp")
    config.private_write_text(staging, json.dumps({
        "pid": os.getpid(), "port": port, "secret": secret,
        "version": __version__, "started_at": time.time()}))
    os.replace(staging, path)


def remove_state(profile: str, secret: str) -> None:
    state = read_state(profile)
    if state and state["secret"] == secret:
        state_path(profile).unlink(missing_ok=True)


def launch_url(state: dict) -> str:
    return f"http://127.0.0.1:{state['port']}/auth?key={state['secret']}"


def _call(state: dict, method: str, path: str) -> dict | None:
    http = requests.Session()
    http.trust_env = False
    try:
        resp = http.request(
            method, f"http://127.0.0.1:{state['port']}{path}", timeout=3, allow_redirects=False,
            headers={"Cookie": f"scele_ui_{state['port']}={state['secret']}", "X-Scele-UI": "1"})
        data = resp.json() if resp.status_code == 200 else None
    except (requests.RequestException, ValueError):
        return None
    return data if isinstance(data, dict) else None


def health(state: dict) -> dict | None:
    data = _call(state, "GET", "/api/health")
    return data if data and data.get("app") == "scele-ui" else None


def running(profile: str) -> dict | None:
    """The state of a live daemon, pruning a state file nothing answers for."""
    state = read_state(profile)
    if state is None:
        state_path(profile).unlink(missing_ok=True)
        return None
    info = health(state)
    if info is None:
        state_path(profile).unlink(missing_ok=True)
        return None
    return {**state, "pid": info.get("pid", state.get("pid")), "version": info.get("version")}


def stop(profile: str) -> bool:
    state = running(profile)
    if state is None:
        return False
    _call(state, "POST", "/api/shutdown")
    deadline = time.monotonic() + STOP_TIMEOUT
    while health(state) and time.monotonic() < deadline:
        time.sleep(0.1)
    if health(state):
        # It still answers with our secret, so the PID it reports is ours to end.
        try:
            os.kill(int(state["pid"]), signal.SIGTERM)
        except (OSError, ValueError) as e:
            raise RequestFailedError(f"could not stop the UI for {profile}: {e}") from e
    remove_state(profile, state["secret"])
    return True


def stop_all() -> list[str]:
    base = config.CONFIG_DIR / "ui"
    if not base.is_dir():
        return []
    return [p.stem for p in sorted(base.glob("*.json")) if stop(p.stem)]


def serve_command(port: int) -> list[str]:
    # A frozen binary is the CLI itself and does not understand `-m`.
    prefix = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, "-m", "scele"]
    return [*prefix, "ui", "_serve", "--port", str(port)]


def _detach_options() -> dict:
    if sys.platform == "win32":
        return {"creationflags": subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP}
    return {"start_new_session": True}


def spawn(profile: str, port: int, static_dir: Path) -> dict:
    state_path(profile).unlink(missing_ok=True)
    log = log_path(profile)
    env = {**os.environ, "SCELE_UI_DIR": str(static_dir),
           "SCELE_PROFILE": "" if profile == "default" else profile,
           "PYINSTALLER_RESET_ENVIRONMENT": "1"}
    with config.private_open(log, "w") as fh:
        proc = subprocess.Popen(serve_command(port), stdout=fh, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, env=env, close_fds=True, **_detach_options())
    deadline = time.monotonic() + START_TIMEOUT
    while time.monotonic() < deadline:
        state = read_state(profile)
        if state and health(state):
            return state
        if proc.poll() is not None:
            break
        time.sleep(0.1)
    if proc.poll() is None:
        proc.terminate()
    tail = "\n".join(log.read_text(encoding="utf-8", errors="replace").strip().splitlines()[-3:])
    raise RequestFailedError(f"the UI server did not start. {tail or f'See {log}'}")


def start(port: int = 0) -> tuple[dict, bool]:
    """Return (state, reused), replacing a daemon left over from another version."""
    profile = profile_name()
    state = running(profile)
    if state and state.get("version") == __version__:
        if port and port != state["port"]:
            raise RequestFailedError(
                f"the UI already runs on port {state['port']}; run `scele ui stop` first")
        return state, True
    static_dir = assets.locate()
    if state:
        stop(profile)
    return spawn(profile, port, static_dir), False
