"""doctor reports each check and never crashes on a broken setup."""

import json

import requests
from click.testing import CliRunner

from scele import config, doctor
from scele.cli import main


def _by_name(report):
    return {c["name"]: c for c in report["checks"]}


def test_doctor_flags_missing_token_and_unreachable_host(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "TOKEN_PATH", tmp_path / "token.json")
    monkeypatch.setattr(config, "WATCHES_DIR", tmp_path / "watches")

    def boom(*a, **k):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(doctor.requests, "get", boom)
    report = doctor.run()
    checks = _by_name(report)
    assert report["ok"] is False
    assert checks["SCELE reachable"]["ok"] is False
    assert checks["token stored"]["ok"] is False
    assert "token valid" not in checks


def test_doctor_ok_with_valid_token(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "TOKEN_PATH", tmp_path / "token.json")
    monkeypatch.setattr(config, "WATCHES_DIR", tmp_path / "watches")
    config.save_token("tok", username="me")

    class Resp:
        status_code = 200

    class Sess:
        def site_info(self, refresh=False):
            return {"fullname": "Me Myself"}

    monkeypatch.setattr(doctor.requests, "get", lambda *a, **k: Resp())
    report = doctor.run(session=Sess())
    assert report["ok"] is True
    assert "Me Myself" in _by_name(report)["token valid"]["detail"]


def test_completion_prints_a_script_for_each_shell():
    for shell in ("bash", "zsh", "fish"):
        result = CliRunner().invoke(main, ["completion", shell])
        assert result.exit_code == 0 and "_SCELE_COMPLETE" in result.output


def test_doctor_command_emits_json(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "TOKEN_PATH", tmp_path / "token.json")
    monkeypatch.setattr(config, "WATCHES_DIR", tmp_path / "watches")
    monkeypatch.setattr(doctor.requests, "get",
                        lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("x")))
    result = CliRunner().invoke(main, ["-c", "doctor"])
    assert result.exit_code == 0
    assert json.loads(result.output)["ok"] is False
