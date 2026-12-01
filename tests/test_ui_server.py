import http.client
import json
import socket
import threading
import time

import pytest

from scele import config
from scele.ui.server import UIServer
from ui_support import Client, make_site, running_stack


@pytest.fixture
def stack(monkeypatch, tmp_path):
    with running_stack(monkeypatch, tmp_path) as pair:
        yield pair


@pytest.fixture
def client(stack):
    c = Client(stack[0])
    c.authorise()
    return c


@pytest.fixture
def signed_in(client):
    return client.login()


def raw(server, path, headers):
    conn = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    conn.putrequest("GET", path, skip_host=True)
    for key, value in headers.items():
        conn.putheader(key, value)
    conn.endheaders()
    status = conn.getresponse().status
    conn.close()
    return status


# ---------------------------------------------------------------- security

def test_launch_link_sets_a_private_cookie(stack):
    c = Client(stack[0])
    r = c.http.get(stack[0].launch_url, allow_redirects=False)
    assert r.status_code == 303 and r.headers["Location"] == "/"
    cookie = r.headers["Set-Cookie"]
    assert cookie.startswith(f"scele_ui_{stack[0].port}=")
    assert "HttpOnly" in cookie and "SameSite=Strict" in cookie


def test_wrong_secret_is_refused(stack):
    r = Client(stack[0]).get("/auth?key=nope")
    assert r.status_code == 403 and "Set-Cookie" not in r.headers


def test_api_needs_the_cookie(stack):
    c = Client(stack[0])
    assert c.get("/api/me").status_code == 403
    c.http.headers["Cookie"] = f"{stack[0].cookie_name}=wrong"
    assert c.get("/api/me").status_code == 403


@pytest.mark.parametrize("host", ["evil.example", "127.0.0.1:1", "localhost"])
def test_foreign_host_header_is_refused(stack, host):
    assert raw(stack[0], "/", {"Host": host}) == 403


def test_localhost_host_is_accepted(stack):
    assert raw(stack[0], "/", {"Host": f"localhost:{stack[0].port}"}) == 200


@pytest.mark.parametrize("headers", [
    {"Origin": "http://evil.example"},
    {"Origin": "null"},
    {"Origin": "http://127.0.0.1:1"},
    {"Sec-Fetch-Site": "cross-site"},
    {"Sec-Fetch-Site": "same-site"},
])
def test_cross_origin_api_calls_are_refused(client, headers):
    assert client.get("/api/me", headers=headers).status_code == 403


def test_writes_need_the_custom_header(client):
    r = client.http.post(client.base + "/api/logout")
    assert r.status_code == 403


def test_no_cors_headers(client):
    r = client.get("/api/me")
    assert not [h for h in r.headers if h.lower().startswith("access-control")]
    assert r.headers["Cache-Control"] == "no-store"


def test_static_pages_carry_a_hashed_csp(client):
    r = client.get("/")
    csp = r.headers["Content-Security-Policy"]
    script = next(p for p in csp.split(";") if p.strip().startswith("script-src"))
    assert "'sha256-" in script and "unsafe" not in script
    assert r.headers["X-Frame-Options"] == "DENY"
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["Referrer-Policy"] == "no-referrer"


@pytest.mark.parametrize("path", ["/../cfg/token.json", "/%2e%2e/cfg/token.json",
                                  "/..%2fcfg%2ftoken.json", "//etc/passwd"])
def test_static_files_cannot_escape_the_site(signed_in, path):
    conn = http.client.HTTPConnection("127.0.0.1", signed_in.server.port, timeout=5)
    conn.request("GET", path)
    resp = conn.getresponse()
    body = resp.read()
    assert resp.status == 404 and b"fake-token" not in body and b"root:" not in body


def test_token_never_reaches_the_browser(signed_in):
    for path in ("/api/me", "/api/courses", "/api/courses/101/resources", "/api/assignments/1003"):
        assert "fake-token" not in signed_in.get(path).text


def test_request_log_omits_query_strings(client, capsys):
    client.get("/api/file?url=secret-query")
    assert "secret-query" not in capsys.readouterr().err


# ---------------------------------------------------------------- account

def test_signed_out_then_login_then_logout(client):
    assert client.get("/api/me").json()["authenticated"] is False
    assert client.get("/api/courses").status_code == 401
    client.login()
    assert client.get("/api/me").json()["user"] == "Sample Student"
    saved = config.token_path().read_text()
    assert "fake-token" in saved and '"password"' not in saved
    client.send("POST", "/api/logout")
    assert not config.token_path().exists()


def test_bad_password_leaves_no_token(client):
    r = client.send("POST", "/api/login", {"username": "student", "password": "nope"})
    assert r.status_code == 400 and r.json()["error"] == "login_failed"
    assert not config.token_path().exists()


def test_dead_token_is_a_401(signed_in):
    config.save_token("stale-token")
    assert signed_in.get("/api/courses").status_code == 401


def test_unenrolled_course_does_not_sign_you_out(signed_in):
    r = signed_in.get("/api/courses/104/contents")
    assert r.status_code == 502 and "not enrolled" in r.json()["message"]


# ---------------------------------------------------------------- reads

@pytest.mark.parametrize("path", [
    "/api/announcements", "/api/courses", "/api/courses/101", "/api/courses/101/contents",
    "/api/courses/101/resources", "/api/courses/101/forums", "/api/courses/101/assignments",
    "/api/courses/101/quizzes", "/api/courses/101/people", "/api/courses/101/updates",
    "/api/courses/101/grades?target=80", "/api/forums/1002", "/api/threads/910",
    "/api/assignments/1003", "/api/assignments/1003/preview?type=text&chars=4", "/api/deadlines",
    "/api/calendar", "/api/today", "/api/since", "/api/notifications", "/api/categories?parent=0",
    "/api/categories/11/courses", "/api/search?q=django&forums=1", "/api/aliases",
])
def test_read_routes(signed_in, path):
    r = signed_in.get(path)
    assert r.status_code == 200, r.text


def test_ui_responses_include_rich_html(signed_in):
    assert "<b>Monday</b>" in signed_in.get("/api/announcements").json()[0]["body_html"]
    assert signed_in.get("/api/courses/101/contents").json()[1]["summary_html"].startswith("<p>")
    assert "<strong>" in signed_in.get("/api/assignments/1003").json()["info"]["instructions_html"]


def test_course_detail_reports_enrolment(signed_in):
    assert signed_in.get("/api/courses/101").json()["enrolled"] is True
    assert signed_in.get("/api/courses/104").json()["enrolled"] is False


def test_calendar_file(signed_in):
    r = signed_in.get("/api/calendar.ics?ahead=60")
    assert r.text.startswith("BEGIN:VCALENDAR")
    assert "attachment" in r.headers["Content-Disposition"]


@pytest.mark.parametrize("path", ["/api/courses/101/grades?target=999", "/api/deadlines?days=x",
                                  "/api/search?q=", "/api/categories?parent=abc"])
def test_bad_input_is_a_400(signed_in, path):
    assert signed_in.get(path).status_code == 400


def test_unknown_route(signed_in):
    assert signed_in.get("/api/nothing").status_code == 404


# ---------------------------------------------------------------- files

def file_path(signed_in, url):
    return signed_in.get("/api/file", params={"url": url})


def test_images_are_inline_and_sandboxed(signed_in, stack):
    r = file_path(signed_in, stack[1].state.file("banner.png"))
    assert r.headers["Content-Type"] == "image/png"
    assert r.headers["Content-Disposition"].startswith("inline")
    assert r.headers["Content-Security-Policy"] == "sandbox"


@pytest.mark.parametrize("name", ["evil.html", "evil.svg", "slides.pdf"])
def test_other_files_download_as_attachments(signed_in, stack, name):
    r = file_path(signed_in, stack[1].state.file(name))
    assert r.headers["Content-Type"] == "application/octet-stream"
    assert r.headers["Content-Disposition"].startswith("attachment")
    assert r.headers["Content-Security-Policy"] == "sandbox"


def test_resource_by_cmid(signed_in):
    r = signed_in.get("/api/file?cmid=1001")
    assert r.content.startswith(b"sample content of syllabus.pdf")


@pytest.mark.parametrize("suffix", [
    "https://evil.example/webservice/pluginfile.php/1/x",
    "{base}/webservice/rest/server.php?wsfunction=x",
    "{base}/webservice/upload.php?x=/pluginfile.php/",
    "{base}/webservice/pluginfile.php/../rest/server.php",
    "{base}/webservice/pluginfile.php/%2e%2e/rest/server.php",
])
def test_file_proxy_only_opens_scele_files(signed_in, stack, suffix):
    r = file_path(signed_in, suffix.format(base=stack[1].base))
    assert r.status_code in (400, 502) and "fake-token" not in r.text


# ---------------------------------------------------------------- writes

def upload(signed_in, name, content=b"work", final=1):
    return signed_in.send("POST", f"/api/assignments/1003/submission?final={final}", data=content,
                          headers={"Content-Type": "application/octet-stream", "X-Filename": name})


def test_file_submission_keeps_only_the_basename(signed_in, stack):
    r = upload(signed_in, "..%2F..%2Fmy%20work.pdf")
    assert r.status_code == 200, r.text
    assert stack[1].state.submissions[501] == {**stack[1].state.submissions[501],
                                               "files": ["my work.pdf"], "status": "submitted"}


def test_draft_is_not_handed_in(signed_in, stack):
    upload(signed_in, "a.pdf", final=0)
    assert stack[1].state.submissions[501]["status"] == "draft"


@pytest.mark.parametrize("name", ["", "..", "%2F"])
def test_bad_file_names_are_refused(signed_in, name):
    assert upload(signed_in, name).status_code == 400


def test_empty_upload_is_refused(signed_in):
    assert upload(signed_in, "a.pdf", content=b"").status_code == 413


def test_text_submission_is_escaped(signed_in, stack):
    signed_in.send("POST", "/api/assignments/1003/submission",
                   {"text": "<script>1</script>\nline", "final": True}).raise_for_status()
    assert stack[1].state.submissions[501]["text"] == "&lt;script&gt;1&lt;/script&gt;<br>line"


def test_submission_warnings_are_failures(signed_in, stack, monkeypatch):
    import fake_moodle
    real = fake_moodle.call

    def rejecting(state, fn, params):
        if fn == "mod_assign_save_submission":
            return [{"item": "x", "message": "Submissions are closed"}]
        return real(state, fn, params)

    monkeypatch.setattr(fake_moodle, "call", rejecting)
    r = upload(signed_in, "a.pdf")
    assert r.status_code == 502 and "closed" in r.json()["message"]


def test_post_reply_subscribe_enrol(signed_in, stack):
    state = stack[1].state
    signed_in.send("POST", "/api/forums/1002/discussions",
                   {"subject": "Hi", "message": "a < b"}).raise_for_status()
    assert state.discussions[601][0]["message"] == "a &lt; b"
    signed_in.send("POST", "/api/posts/9100/replies", {"message": "yes"}).raise_for_status()
    assert state.posts[910][-1]["message"] == "yes"
    r = signed_in.send("POST", "/api/forums/1002/subscription", {"subscribed": True})
    assert r.json()["subscribed"] is True and 601 in state.subscribed
    assert signed_in.send("POST", "/api/courses/104/enrol", {"key": "wrong"}).status_code == 502
    signed_in.send("POST", "/api/courses/104/enrol", {"key": "key"}).raise_for_status()
    assert 104 in state.enrolled


@pytest.mark.parametrize("path,body", [
    ("/api/forums/1002/discussions", {"subject": " ", "message": "x"}),
    ("/api/posts/9100/replies", {}),
    ("/api/forums/1002/subscription", {"subscribed": "yes"}),
    ("/api/aliases", None),
])
def test_invalid_writes_do_not_reach_scele(signed_in, stack, path, body):
    before = len(stack[1].state.calls)
    r = signed_in.send("PUT" if path == "/api/aliases" else "POST", path, body)
    assert r.status_code == 400
    assert not [c for c in stack[1].state.calls[before:] if "add" in c or "set_" in c]


def test_non_json_body_is_refused(signed_in):
    r = signed_in.send("POST", "/api/logout", data="a=1",
                       headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.status_code == 415 and config.token_path().exists()


def test_aliases_round_trip(client):
    r = client.send("PUT", "/api/aliases", {"name": "pbp", "course_id": "101"})
    assert r.json() == {"pbp": "101"}
    assert client.send("DELETE", "/api/aliases?name=pbp").json() == {}
    assert client.send("DELETE", "/api/aliases?name=pbp").status_code == 404


# ---------------------------------------------------------------- idle

def test_only_user_activity_keeps_the_server_alive(monkeypatch, tmp_path):
    server = UIServer(make_site(tmp_path), idle_seconds=0.6)
    thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.05})
    thread.start()
    server.watch_idle()
    c = Client(server)
    c.authorise()
    for _ in range(5):
        time.sleep(0.25)
        assert c.send("POST", "/api/heartbeat").ok
    assert thread.is_alive()
    deadline = time.time() + 4
    while thread.is_alive() and time.time() < deadline:
        try:
            c.get("/api/health", timeout=1)
        except Exception:
            break
        time.sleep(0.1)
    thread.join(timeout=2)
    server.server_close()
    assert not thread.is_alive()


def test_never_idle_with_a_request_in_flight(tmp_path):
    server = UIServer(make_site(tmp_path), idle_seconds=0)
    server.enter()
    assert not server.is_idle()
    server.leave()
    assert server.is_idle()
    server.server_close()


def test_binding_never_waits_on_dns(monkeypatch, tmp_path):
    monkeypatch.setattr(socket, "getfqdn", lambda *a: pytest.fail("reverse DNS lookup"))
    UIServer(make_site(tmp_path)).server_close()
