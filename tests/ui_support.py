import json
import threading
from contextlib import contextmanager

import requests

import fake_moodle
from scele import config
from scele.ui.server import UIServer


def make_site(root):
    site = root / "site"
    site.mkdir(parents=True)
    (site / "index.html").write_text("<html><script>var a=1</script>home</html>", encoding="utf-8")
    (site / "404.html").write_text("<html>missing</html>", encoding="utf-8")
    return site


def isolate(monkeypatch, tmp_path, base):
    cfg = tmp_path / "cfg"
    monkeypatch.setattr(config, "CONFIG_DIR", cfg)
    monkeypatch.setattr(config, "TOKEN_PATH", cfg / "token.json")
    monkeypatch.setenv("SCELE_BASE_URL", base)
    monkeypatch.delenv("SCELE_PROFILE", raising=False)
    return cfg


class Client:
    def __init__(self, server):
        self.server = server
        self.base = f"http://127.0.0.1:{server.port}"
        self.http = requests.Session()
        self.http.trust_env = False

    def authorise(self):
        self.http.get(self.server.launch_url, allow_redirects=False).raise_for_status()
        self.http.headers["Cookie"] = f"{self.server.cookie_name}={self.server.secret}"

    def get(self, path, **kw):
        return self.http.get(self.base + path, allow_redirects=False, **kw)

    def send(self, method, path, body=None, headers=None, data=None):
        headers = {"X-Scele-UI": "1", **(headers or {})}
        if body is not None:
            data = json.dumps(body)
            headers["Content-Type"] = "application/json"
        return self.http.request(method, self.base + path, data=data, headers=headers)

    def login(self):
        r = self.send("POST", "/api/login", {"username": "student", "password": "password"})
        r.raise_for_status()
        return self


@contextmanager
def running_stack(monkeypatch, tmp_path):
    moodle = fake_moodle.start()
    isolate(monkeypatch, tmp_path, moodle.base)
    server = UIServer(make_site(tmp_path))
    threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
    try:
        yield server, moodle
    finally:
        server.shutdown()
        server.server_close()
        moodle.shutdown()
        moodle.server_close()
