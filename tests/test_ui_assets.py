import hashlib
import io
import tarfile

import pytest

from scele.session import RequestFailedError
from scele.ui import assets
from ui_support import isolate, make_site


def archive(entries):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, data, kind in entries:
            info = tarfile.TarInfo(name)
            info.type = kind
            if kind == tarfile.REGTYPE:
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
            else:
                info.linkname = data.decode()
                tar.addfile(info)
    return buf.getvalue()


GOOD = [("./index.html", b"<html></html>", tarfile.REGTYPE),
        ("./_next/a.js", b"1", tarfile.REGTYPE)]


@pytest.fixture
def release(monkeypatch, tmp_path):
    isolate(monkeypatch, tmp_path, "http://127.0.0.1:9")
    monkeypatch.delenv("SCELE_UI_DIR", raising=False)
    monkeypatch.setattr(assets, "PACKAGED", tmp_path / "absent")
    files = {}

    def publish(blob, digest=None):
        name = assets.archive_name()
        files[name] = blob
        files["checksums.txt"] = f"{digest or hashlib.sha256(blob).hexdigest()}  {name}\n".encode()

    monkeypatch.setattr(assets, "_fetch", lambda url: files[url.rsplit("/", 1)[-1]])
    return publish


def test_download_verifies_and_caches(release):
    release(archive(GOOD))
    path = assets.locate()
    assert path == assets.cache_dir() and (path / "_next" / "a.js").exists()
    release(b"changed")
    assert assets.locate() == path


def test_checksum_mismatch_installs_nothing(release):
    release(archive(GOOD), digest="0" * 64)
    with pytest.raises(RequestFailedError, match="checksum"):
        assets.locate()
    assert not assets.cache_dir().exists()


def test_missing_checksum_entry(release, monkeypatch):
    monkeypatch.setattr(assets, "_fetch", lambda url: b"abc  other.tar.gz\n")
    with pytest.raises(RequestFailedError, match="no entry"):
        assets.locate()


@pytest.mark.parametrize("entry", [
    ("../escape", b"x", tarfile.REGTYPE),
    ("/abs", b"x", tarfile.REGTYPE),
    ("a/../../escape", b"x", tarfile.REGTYPE),
    ("c:\\escape", b"x", tarfile.REGTYPE),
    ("link", b"/etc/passwd", tarfile.SYMTYPE),
    ("hard", b"index.html", tarfile.LNKTYPE),
])
def test_unsafe_archives_are_rejected(release, tmp_path, entry):
    release(archive(GOOD + [entry]))
    with pytest.raises(RequestFailedError, match="unsafe"):
        assets.locate()
    assert not assets.cache_dir().exists()
    assert not list(tmp_path.rglob("escape"))


def test_override_directory(monkeypatch, tmp_path):
    site = make_site(tmp_path)
    monkeypatch.setenv("SCELE_UI_DIR", str(site))
    assert assets.locate() == site.resolve()
    monkeypatch.setenv("SCELE_UI_DIR", str(tmp_path / "nope"))
    with pytest.raises(RequestFailedError):
        assets.locate()
