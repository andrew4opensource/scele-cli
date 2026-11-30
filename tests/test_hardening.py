import os
import stat
import sys
from pathlib import Path

import pytest

from scele import api, config
from scele.session import RequestFailedError, post_same_origin

BASE = "https://scele.example"


class _Resp:
    def __init__(self, status=200, location=None):
        self.status_code = status
        self.headers = {"location": location} if location else {}

    def close(self):
        pass


class _Http:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, url, **kw):
        assert kw["allow_redirects"] is False
        self.calls.append(url)
        return self.responses.pop(0)


@pytest.mark.parametrize("status", [301, 302, 307, 308])
def test_post_refuses_cross_origin_redirect(status):
    http = _Http(_Resp(status, "https://evil.example/steal"))
    with pytest.raises(RequestFailedError, match="non-SCELE"):
        post_same_origin(http, BASE, f"{BASE}/x", data={"token": "T"})
    assert http.calls == [f"{BASE}/x"]


def test_post_follows_same_origin_307_and_refuses_302():
    ok = _Resp(200)
    http = _Http(_Resp(307, "/y"), ok)
    assert post_same_origin(http, BASE, f"{BASE}/x", data={}) is ok
    assert http.calls == [f"{BASE}/x", f"{BASE}/y"]
    with pytest.raises(RequestFailedError, match="unexpected redirect"):
        post_same_origin(_Http(_Resp(302, "/y")), BASE, f"{BASE}/x", data={})


class _DlResponse:
    status_code = 200
    is_redirect = False
    headers = {"content-disposition": 'attachment; filename=".zshrc"', "content-length": "3"}

    def raise_for_status(self):
        pass

    def iter_content(self, n):
        yield b"new"

    def close(self):
        pass


class _DlHttp:
    def get(self, *a, **k):
        return _DlResponse()


class _DlSession:
    base = BASE
    token = "T"
    http = _DlHttp()

    def same_origin(self, url):
        return True

    def pluginfile_url(self, u):
        return f"{BASE}/webservice/pluginfile.php/1/x/.zshrc?token=T"


def test_download_never_overwrites_by_default(tmp_path: Path):
    (tmp_path / ".zshrc").write_text("original")
    with pytest.raises(RequestFailedError, match="already exists"):
        api.download(_DlSession(), "/pluginfile.php/1/x/.zshrc", tmp_path)
    assert (tmp_path / ".zshrc").read_text() == "original"


def test_download_overwrites_with_flag(tmp_path: Path):
    (tmp_path / ".zshrc").write_text("original")
    api.download(_DlSession(), "/pluginfile.php/1/x/.zshrc", tmp_path, overwrite=True)
    assert (tmp_path / ".zshrc").read_text() == "new"


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX modes")
def test_token_and_config_dir_are_private(tmp_path, monkeypatch):
    old = os.umask(0o022)
    try:
        cfg = tmp_path / "cfg"
        monkeypatch.setattr(config, "CONFIG_DIR", cfg)
        monkeypatch.setattr(config, "TOKEN_PATH", cfg / "token.json")
        monkeypatch.setattr(config, "WATCHES_DIR", cfg / "watches")
        config.save_token("T", "u")
        assert stat.S_IMODE((cfg / "token.json").stat().st_mode) == 0o600
        assert stat.S_IMODE(cfg.stat().st_mode) == 0o700
        from scele import watch
        watch.create("w", ["grades", "1"], interval=60, webhooks=[], headers=["A: b"], on="change")
        d = config.watches_dir() / "w"
        watch._append_event("w", {"event": "x"})
        assert stat.S_IMODE(d.stat().st_mode) == 0o700
        for name in ("watch.json", "events.jsonl"):
            assert stat.S_IMODE((d / name).stat().st_mode) == 0o600
    finally:
        os.umask(old)
