"""Locate the built web frontend, downloading it from the matching release if needed."""

import hashlib
import os
import shutil
import sys
import tarfile
import tempfile
from pathlib import Path, PurePosixPath

import requests

from .. import __version__, config
from ..session import RequestFailedError

RELEASES = "https://github.com/Andrew4Coding/scele-cli/releases/download"
PACKAGED = Path(__file__).resolve().parent / "static"
_MAX_ARCHIVE = 60 * 1024 * 1024


def _usable(path: Path) -> bool:
    return (path / "index.html").is_file()


def cache_dir(version: str = __version__) -> Path:
    return config.CONFIG_DIR / "ui" / "assets" / version


def archive_name(version: str = __version__) -> str:
    return f"scele-ui-{version}.tar.gz"


def locate() -> Path:
    override = os.environ.get("SCELE_UI_DIR")
    if override:
        if not _usable(Path(override)):
            raise RequestFailedError(f"SCELE_UI_DIR has no index.html: {override}")
        return Path(override).resolve()
    for candidate in (PACKAGED, cache_dir()):
        if _usable(candidate):
            return candidate
    return download()


def _fetch(url: str) -> bytes:
    try:
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
    except requests.RequestException as e:
        raise RequestFailedError(
            f"could not download the web UI ({e}). Check your connection, build it from a "
            "checkout with `make ui`, or point SCELE_UI_DIR at a built copy.") from e
    if len(resp.content) > _MAX_ARCHIVE:
        raise RequestFailedError("web UI download is unexpectedly large; refusing it")
    return resp.content


def _expected_digest(checksums: str, name: str) -> str:
    for line in checksums.splitlines():
        parts = line.split()
        if len(parts) == 2 and parts[1].lstrip("*") == name:
            return parts[0].lower()
    raise RequestFailedError(f"checksums.txt has no entry for {name}")


def extract(archive: Path, dest: Path) -> None:
    """Unpack regular files only; anything that could land outside `dest` aborts."""
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            rel = PurePosixPath(member.name)
            if rel.is_absolute() or ".." in rel.parts or "\\" in member.name or ":" in member.name:
                raise RequestFailedError(f"unsafe path in web UI archive: {member.name!r}")
            if member.isdir():
                continue
            if not member.isfile():
                raise RequestFailedError(f"unsafe entry in web UI archive: {member.name!r}")
            target = dest.joinpath(*rel.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)


def download(version: str = __version__) -> Path:
    name = archive_name(version)
    base = f"{RELEASES}/v{version}"
    print(f"Downloading the web UI for v{version}...", file=sys.stderr)
    expected = _expected_digest(_fetch(f"{base}/checksums.txt").decode("utf-8", "replace"), name)
    blob = _fetch(f"{base}/{name}")
    if hashlib.sha256(blob).hexdigest() != expected:
        raise RequestFailedError("web UI checksum mismatch; refusing to install it")
    dest = cache_dir(version)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        archive = Path(tmp) / name
        archive.write_bytes(blob)
        staging = Path(tmp) / "site"
        staging.mkdir()
        extract(archive, staging)
        if not _usable(staging):
            raise RequestFailedError("web UI archive has no index.html")
        shutil.rmtree(dest, ignore_errors=True)
        os.replace(staging, dest)
    return dest
