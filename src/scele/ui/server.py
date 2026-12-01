"""The UI's HTTP server: security checks, static files, JSON API and idle shutdown."""

import base64
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import socketserver
import sys
import tempfile
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, unquote, urlsplit

import requests

from .. import __version__, config
from ..auth import LoginError
from ..session import NotAuthenticatedError, RequestFailedError, SceleSession, redact
from . import routes

IDLE_SECONDS = 2 * 60 * 60
MAX_JSON = 1024 * 1024
_INLINE_SCRIPT = re.compile(rb"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.DOTALL | re.IGNORECASE)
_MIME = {".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
         ".html": "text/html", ".json": "application/json", ".txt": "text/plain",
         ".svg": "image/svg+xml", ".woff2": "font/woff2", ".ico": "image/x-icon",
         ".png": "image/png", ".webp": "image/webp", ".map": "application/json"}


def _csp(html: bytes) -> str:
    hashes = " ".join(
        "'sha256-" + base64.b64encode(hashlib.sha256(m.group(1)).digest()).decode() + "'"
        for m in _INLINE_SCRIPT.finditer(html) if m.group(1)
    )
    return ("default-src 'self'; "
            f"script-src 'self' {hashes}; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; "
            "form-action 'self'; frame-ancestors 'none'")


class UIServer(ThreadingHTTPServer):
    daemon_threads = True
    # The default backlog of 5 drops a browser's parallel asset requests.
    request_queue_size = 128
    allow_reuse_address = os.name != "nt"

    def __init__(self, static_dir: Path, port: int = 0, secret: str | None = None,
                 idle_seconds: float = IDLE_SECONDS):
        super().__init__(("127.0.0.1", port), Handler)
        self.static_dir = Path(static_dir).resolve()
        self.secret = secret or secrets.token_urlsafe(32)
        self.port = self.server_address[1]
        self.idle_seconds = idle_seconds
        self.cookie_name = f"scele_ui_{self.port}"
        self._lock = threading.Lock()
        self._inflight = 0
        self._last_activity = time.monotonic()

    def server_bind(self):
        # HTTPServer's version calls socket.getfqdn, whose reverse DNS lookup can stall for
        # longer than the daemon's start timeout on some macOS machines.
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    @property
    def launch_url(self) -> str:
        return f"http://127.0.0.1:{self.port}/auth?key={self.secret}"

    def touch(self) -> None:
        self._last_activity = time.monotonic()

    def enter(self) -> None:
        with self._lock:
            self._inflight += 1

    def leave(self) -> None:
        with self._lock:
            self._inflight -= 1

    def is_idle(self) -> bool:
        with self._lock:
            return self._inflight == 0 and time.monotonic() - self._last_activity >= self.idle_seconds

    def request_shutdown(self) -> None:
        threading.Thread(target=self.shutdown, daemon=True).start()

    def watch_idle(self) -> None:
        def loop():
            while not self.is_idle():
                time.sleep(min(30.0, max(self.idle_seconds / 4, 0.05)))
            print("idle timeout reached; stopping", file=sys.stderr, flush=True)
            self.shutdown()
        threading.Thread(target=loop, daemon=True).start()

    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], (BrokenPipeError, ConnectionError)):
            return
        super().handle_error(request, client_address)


class Handler(BaseHTTPRequestHandler):
    server: UIServer
    server_version = "scele-ui"
    sys_version = ""
    timeout = 120

    def log_message(self, fmt, *args):
        return

    def log_request_line(self, status: int) -> None:
        path = urlsplit(self.path).path
        print(f"{time.strftime('%H:%M:%S')} {self.command} {path} {status}", file=sys.stderr, flush=True)

    def do_GET(self):
        self._dispatch()

    do_HEAD = do_POST = do_PUT = do_DELETE = do_GET

    # ------------------------------------------------------------- replies

    def _head(self, status: int, headers: dict[str, str]) -> None:
        self.send_response(status)
        for key, value in {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                           "X-Frame-Options": "DENY", **headers}.items():
            self.send_header(key, value)
        self.end_headers()
        if status >= 400:
            self.log_request_line(status)

    def _send(self, status: int, body: bytes, ctype: str, headers: dict | None = None) -> None:
        self._head(status, {"Content-Type": ctype, "Content-Length": str(len(body)), **(headers or {})})
        if self.command != "HEAD":
            self.wfile.write(body)

    def _json(self, data, status: int = 200) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8", {"Cache-Control": "no-store"})

    def _error(self, status: int, code: str, message: str) -> None:
        token = (config.load_token() or {}).get("token")
        self._json({"ok": False, "error": code, "message": redact(message, token)}, status)

    # ------------------------------------------------------------- security

    def _host_ok(self) -> bool:
        port = self.server.port
        return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _origin_ok(self) -> bool:
        origin = self.headers.get("Origin")
        if origin is not None and origin != f"http://{self.headers.get('Host')}":
            return False
        return self.headers.get("Sec-Fetch-Site") in (None, "same-origin", "none")

    def _matches_secret(self, candidate: str) -> bool:
        return hmac.compare_digest(candidate.encode("utf-8"), self.server.secret.encode("utf-8"))

    def _has_cookie(self) -> bool:
        for part in self.headers.get("Cookie", "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == self.server.cookie_name and self._matches_secret(value):
                return True
        return False

    # ------------------------------------------------------------- dispatch

    def _dispatch(self) -> None:
        url = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query, keep_blank_values=True).items()}
        if not self._host_ok():
            return self._send(403, b"forbidden host", "text/plain")
        if url.path == "/auth":
            return self._authorise(query.get("key", ""))
        if url.path == "/api" or url.path.startswith("/api/"):
            return self._api(url.path, query)
        if self.command not in ("GET", "HEAD"):
            return self._send(405, b"method not allowed", "text/plain")
        return self._static(url.path)

    def _authorise(self, key: str) -> None:
        if self.command != "GET" or not self._matches_secret(key):
            return self._send(403, b"This link has expired. Run `scele ui` again.", "text/plain")
        self.server.touch()
        cookie = f"{self.server.cookie_name}={self.server.secret}; Path=/; HttpOnly; SameSite=Strict"
        self._send(303, b"", "text/plain",
                   {"Location": "/", "Set-Cookie": cookie, "Cache-Control": "no-store"})

    def _api(self, path: str, query: dict) -> None:
        if not self._origin_ok():
            return self._error(403, "forbidden", "cross-origin requests are not allowed")
        if not self._has_cookie():
            return self._error(403, "forbidden", "open the UI with `scele ui`")
        writing = self.command not in ("GET", "HEAD")
        if writing and self.headers.get("X-Scele-UI") != "1":
            return self._error(403, "forbidden", "missing X-Scele-UI header")

        if path == "/api/health" and self.command == "GET":
            return self._json({"ok": True, "app": "scele-ui", "version": __version__, "pid": os.getpid()})
        if path == "/api/shutdown" and self.command == "POST":
            self._json({"ok": True})
            return self.server.request_shutdown()
        if path == "/api/heartbeat" and self.command == "POST":
            self.server.touch()
            return self._json({"ok": True})

        found = routes.match(self.command, path)
        if not found:
            return self._error(404, "not_found", "no such endpoint")
        fn, params, needs_auth, accepts_upload = found
        self.server.enter()
        try:
            with tempfile.TemporaryDirectory(prefix="scele-body-") as tmp:
                self._run(fn, params, query, needs_auth, accepts_upload, Path(tmp))
        finally:
            self.server.leave()

    def _read_body(self, accepts_upload: bool, tmp: Path) -> tuple[dict, Path | None]:
        if self.command in ("GET", "HEAD"):
            return {}, None
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise routes.BadRequest("bad Content-Length") from None
        ctype = self.headers.get("Content-Type", "").split(";")[0].strip().lower()
        if accepts_upload and ctype == "application/octet-stream":
            if not 0 < length <= routes.MAX_UPLOAD:
                raise routes.BadRequest("file must be between 1 byte and 200 MB", 413)
            target = tmp / "upload.bin"
            remaining = length
            with open(target, "wb") as fh:
                while remaining:
                    chunk = self.rfile.read(min(65536, remaining))
                    if not chunk:
                        raise routes.BadRequest("upload was interrupted")
                    fh.write(chunk)
                    remaining -= len(chunk)
            return {}, target
        if not 0 <= length <= MAX_JSON:
            raise routes.BadRequest("request body is too large", 413)
        raw = self.rfile.read(length)
        if not raw:
            return {}, None
        if ctype != "application/json":
            raise routes.BadRequest("expected application/json", 415)
        try:
            body = json.loads(raw)
        except ValueError:
            raise routes.BadRequest("body is not valid JSON") from None
        if not isinstance(body, dict):
            raise routes.BadRequest("body must be a JSON object")
        return body, None

    def _run(self, fn, params, query, needs_auth, accepts_upload, tmp: Path) -> None:
        try:
            body, upload = self._read_body(accepts_upload, tmp)
            if needs_auth and not config.load_token():
                raise NotAuthenticatedError("not signed in")
            req = routes.Request(params=params, query=query, body=body, headers=self.headers, upload=upload)
            result = fn(req)
        except routes.BadRequest as e:
            return self._error(e.status, "bad_request", str(e))
        except LoginError as e:
            return self._error(400 if e.code == "login_failed" else 502, e.code, str(e))
        except NotAuthenticatedError as e:
            if _token_still_works():
                return self._error(502, "request_failed", str(e).replace(" — run `scele login`", ""))
            return self._error(401, "not_authenticated", str(e))
        except RequestFailedError as e:
            return self._error(502, "request_failed", str(e))
        except requests.RequestException as e:
            return self._error(502, "request_failed", f"could not reach SCELE: {e}")
        except Exception as e:  # noqa: BLE001 - every failure must reach the UI as JSON
            return self._error(500, "request_failed", f"{type(e).__name__}: {e}")
        if isinstance(result, routes.FileReply):
            return self._file(result)
        if isinstance(result, routes.RawReply):
            return self._send(200, result.body, result.content_type, {
                "Cache-Control": "no-store",
                "Content-Disposition": f'attachment; filename="{result.filename}"'})
        self._json(result)

    def _file(self, reply: routes.FileReply) -> None:
        disposition = "inline" if reply.inline else "attachment"
        headers = {
            "Content-Type": reply.content_type if reply.inline else "application/octet-stream",
            "Content-Disposition": f"{disposition}; filename*=UTF-8''{quote(reply.filename, safe='')}",
            "Content-Security-Policy": "sandbox",
            "Cache-Control": "no-store",
        }
        length = reply.response.headers.get("content-length")
        if length and length.isdigit() and not reply.response.headers.get("content-encoding"):
            headers["Content-Length"] = length
        try:
            self._head(200, headers)
            if self.command != "HEAD":
                for chunk in reply.response.iter_content(65536):
                    self.wfile.write(chunk)
        finally:
            reply.response.close()

    def _static(self, path: str) -> None:
        root = self.server.static_dir
        try:
            target = (root / unquote(path).lstrip("/")).resolve()
            if target != root and root not in target.parents:
                raise ValueError
            if target.is_dir():
                target = target / "index.html"
            status = HTTPStatus.OK
            if not target.is_file():
                target, status = root / "404.html", HTTPStatus.NOT_FOUND
            body = target.read_bytes()
        except (ValueError, OSError):
            return self._send(404, b"not found", "text/plain")
        suffix = target.suffix.lower()
        ctype = _MIME.get(suffix) or mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype == "application/json":
            ctype += "; charset=utf-8"
        headers = {"Cache-Control": "public, max-age=31536000, immutable"
                   if path.startswith("/_next/static/") else "no-store"}
        if suffix == ".html":
            headers["Content-Security-Policy"] = _csp(body)
        self._send(status, body, ctype, headers)


def _token_still_works() -> bool:
    """Moodle uses the same error codes for a dead token and for a course you cannot open."""
    try:
        SceleSession().site_info(refresh=True)
    except NotAuthenticatedError:
        return False
    except (RequestFailedError, requests.RequestException):
        return True
    return True
