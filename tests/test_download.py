from pathlib import Path

from scele import api


class _Response:
    url = "https://scele.example/webservice/pluginfile.php/1/mod_resource/content/0/file.txt?token=T"
    status_code = 200
    is_redirect = False
    headers = {
        "content-disposition": 'attachment; filename="file.txt"',
        "content-length": "6",
    }

    def __init__(self):
        self.closed = False

    def raise_for_status(self):
        return None

    def iter_content(self, chunk_size):
        assert chunk_size == 8192
        yield b"abc"
        yield b""
        yield b"def"

    def close(self):
        self.closed = True


class _Http:
    def __init__(self, response):
        self.response = response

    def get(self, url, params, stream, timeout, allow_redirects):
        assert url == (
            "https://scele.example/webservice/pluginfile.php"
            "/1/mod_resource/content/0/file.txt?token=T"
        )
        assert params == {"forcedownload": "1"}
        assert stream is True
        assert timeout == 120
        assert allow_redirects is False
        return self.response


class _Session:
    base = "https://scele.example"
    token = "T"

    def __init__(self, response):
        self.http = _Http(response)

    def same_origin(self, url):
        from scele.session import SceleSession

        return SceleSession.same_origin(self, url)

    def pluginfile_url(self, file_url):
        from scele.session import SceleSession

        return SceleSession.pluginfile_url(self, file_url)


def test_download_reports_progress_and_closes_response(tmp_path: Path):
    response = _Response()
    progress = []

    destination = api.download(
        _Session(response),
        "/pluginfile.php/1/mod_resource/content/0/file.txt",
        tmp_path,
        progress=lambda downloaded, total: progress.append((downloaded, total)),
    )

    assert destination == tmp_path / "file.txt"
    assert destination.read_bytes() == b"abcdef"
    assert progress == [(0, 6), (3, 6), (6, 6)]
    assert response.closed is True


class _EvilResponse(_Response):
    headers = {
        "content-disposition": 'attachment; filename="../../../../etc/evil.txt"',
        "content-length": "6",
    }


def test_download_strips_path_traversal_from_filename(tmp_path: Path):
    destination = api.download(
        _Session(_EvilResponse()),
        "/pluginfile.php/1/mod_resource/content/0/file.txt",
        tmp_path,
    )

    assert destination == (tmp_path / "evil.txt").resolve()
    assert destination.read_bytes() == b"abcdef"


import pytest

from scele.session import RequestFailedError, SceleSession, redact


def _real_session(token="SECRET123"):
    s = SceleSession(token=token)
    s.base = "https://scele.example"
    return s


def test_pluginfile_url_refuses_foreign_host():
    s = _real_session()
    for bad in (
        "http://127.0.0.1:1234/not-a-plugin",
        "https://evil.example/pluginfile.php/1/x",
        "https://scele.example.evil.com/pluginfile.php/1/x",
        "http://scele.example/pluginfile.php/1/x",
    ):
        with pytest.raises(RequestFailedError):
            s.pluginfile_url(bad)


def test_pluginfile_url_accepts_scele_host_and_relative():
    s = _real_session()
    assert s.pluginfile_url("https://scele.example/pluginfile.php/1/a.txt").endswith(
        "/webservice/pluginfile.php/1/a.txt?token=SECRET123"
    )
    assert s.pluginfile_url("//evil.example/pluginfile.php/1/a.txt").startswith(
        "https://scele.example/"
    )


def test_download_refuses_cross_host_redirect(tmp_path: Path):
    class Redirect(_Response):
        status_code = 302
        is_redirect = True
        headers = {"location": "https://evil.example/steal"}

    with pytest.raises(RequestFailedError, match="non-SCELE"):
        api.download(_Session(Redirect()), "/pluginfile.php/1/mod_resource/content/0/file.txt", tmp_path)


def test_download_http_error_has_no_token(tmp_path: Path):
    import requests

    class Boom(_Response):
        status_code = 404

        def raise_for_status(self):
            raise requests.HTTPError("404 for url: https://x/?token=T", response=self)

    with pytest.raises(RequestFailedError) as exc:
        api.download(_Session(Boom()), "/pluginfile.php/1/mod_resource/content/0/file.txt", tmp_path)
    assert "T" not in str(exc.value).replace("HTTP", "")


def test_redact_strips_token():
    assert "SECRET123" not in redact("GET https://h/?a=1&token=SECRET123&b=2")
    assert "SECRET123" not in redact("bad SECRET123 here", "SECRET123")
    assert "SECRET123" not in redact("wstoken=SECRET123")
