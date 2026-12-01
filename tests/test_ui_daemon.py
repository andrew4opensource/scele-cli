import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scele import update as updater
from scele.ui import daemon
from ui_support import isolate, make_site

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def env(monkeypatch, tmp_path):
    cfg = isolate(monkeypatch, tmp_path, "http://127.0.0.1:9")
    site = make_site(tmp_path)
    monkeypatch.setenv("SCELE_CONFIG_DIR", str(cfg))
    monkeypatch.setenv("SCELE_UI_DIR", str(site))
    monkeypatch.setenv("PYTHONPATH", str(ROOT / "src"))
    yield cfg
    daemon.stop_all()


def cli(*args):
    proc = subprocess.run([sys.executable, "-m", "scele", "-c", *args],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_start_reuse_status_stop(env):
    first = cli("ui", "--no-open")
    assert first["reused"] is False and "/auth?key=" in first["url"]
    second = cli("ui", "--no-open")
    assert second["reused"] is True and second["url"] == first["url"]
    status = cli("ui", "status")
    assert status["running"] is True and status["port"] == first["port"]
    assert cli("ui", "stop") == {"ok": True, "action": "ui-stop", "stopped": ["default"]}
    assert cli("ui", "status")["running"] is False
    assert not (env / "ui" / "default.json").exists()


@pytest.mark.skipif(os.name == "nt", reason="POSIX permissions")
def test_state_and_log_are_private(env):
    cli("ui", "--no-open")
    for name in ("default.json", "default.log"):
        assert (env / "ui" / name).stat().st_mode & 0o077 == 0


def test_each_profile_has_its_own_daemon(env):
    a = cli("ui", "--no-open")
    b = cli("--profile", "other", "ui", "--no-open")
    assert a["port"] != b["port"] and b["profile"] == "other"
    assert sorted(cli("ui", "stop", "--all")["stopped"]) == ["default", "other"]


def test_another_version_is_replaced(env, monkeypatch):
    first, _ = daemon.start()
    monkeypatch.setattr(daemon, "__version__", "9.9.9")
    second, reused = daemon.start()
    assert not reused and second["secret"] != first["secret"]
    assert daemon.health(first) is None


def test_changing_port_needs_a_stop(env):
    state, _ = daemon.start()
    with pytest.raises(Exception, match="scele ui stop"):
        daemon.start(state["port"] + 1)


def test_taken_port_fails_clearly(env):
    state, _ = daemon.start()
    proc = subprocess.run([sys.executable, "-m", "scele", "--profile", "two", "ui", "--no-open",
                           "--port", str(state["port"])], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1
    assert "cannot listen" in json.loads(proc.stderr)["message"]


def test_stale_state_is_pruned(env):
    path = daemon.state_path("default")
    path.write_text(json.dumps({"pid": os.getpid(), "port": 1, "secret": "x"}))
    assert daemon.running("default") is None
    assert not path.exists()
    assert daemon.stop("default") is False


def test_frozen_binary_is_not_run_with_dash_m(monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert daemon.serve_command(0) == [sys.executable, "ui", "_serve", "--port", "0"]
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert daemon.serve_command(0)[1:3] == ["-m", "scele"]


def test_update_stops_the_ui_first(monkeypatch):
    order = []
    monkeypatch.setattr(updater, "resolve_tag", lambda v: "v99.0.0")
    monkeypatch.setattr(updater, "detect_method", lambda: "pipx")
    monkeypatch.setattr(updater, "refresh_skills", lambda tag: [])
    monkeypatch.setattr(updater.ui_daemon, "stop_all", lambda: order.append("stop") or ["default"])
    monkeypatch.setattr(updater, "_run", lambda cmd, env=None: order.append("install"))
    result = updater.update()
    assert order == ["stop", "install"] and result["ui_stopped"] == ["default"]


def test_update_check_leaves_the_ui_running(monkeypatch):
    monkeypatch.setattr(updater, "resolve_tag", lambda v: "v99.0.0")
    monkeypatch.setattr(updater.ui_daemon, "stop_all", lambda: pytest.fail("stopped"))
    updater.update(check=True)
