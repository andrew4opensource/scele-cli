"""sync mirrors resources and only re-downloads new or changed files."""

from scele import api, sync
from scele.models import Course, Resource


def _resources(modified=1):
    return [
        Resource(cmid="10", name="Slides", type="resource", filename="w1.pdf", section="Week 1",
                 fileurl="https://x/webservice/pluginfile.php/1/a/w1.pdf", filesize=5,
                 modified=modified),
        Resource(cmid="11", name="Link", type="url", fileurl="https://example.org/page"),
    ]


def _setup(monkeypatch, tmp_path, calls, modified):
    monkeypatch.setattr(api, "my_courses",
                        lambda s: [Course(id="2", name="DDP2", url="", shortname="DDP2")])
    monkeypatch.setattr(api, "resources", lambda s, cid: _resources(modified))

    def fake_download(s, url, out_dir, progress=None):
        calls.append(url)
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / "w1.pdf"
        p.write_bytes(b"12345")
        return p

    monkeypatch.setattr(api, "download", fake_download)


def test_sync_downloads_once_then_skips_unchanged(monkeypatch, tmp_path):
    calls = []
    _setup(monkeypatch, tmp_path, calls, modified=1)
    first = sync.sync(object(), [], tmp_path)
    assert first["new"] == 1 and first["unchanged"] == 0 and len(calls) == 1
    assert (tmp_path / "DDP2" / "Week 1" / "w1.pdf").is_file()

    second = sync.sync(object(), [], tmp_path)
    assert second["new"] == 0 and second["unchanged"] == 1 and len(calls) == 1


def test_sync_redownloads_when_modified_changes(monkeypatch, tmp_path):
    calls = []
    _setup(monkeypatch, tmp_path, calls, modified=1)
    sync.sync(object(), [], tmp_path)
    _setup(monkeypatch, tmp_path, calls, modified=2)
    out = sync.sync(object(), [], tmp_path)
    assert out["updated"] == 1 and len(calls) == 2


def test_sync_dry_run_writes_nothing(monkeypatch, tmp_path):
    calls = []
    _setup(monkeypatch, tmp_path, calls, modified=1)
    out = sync.sync(object(), [], tmp_path, dry_run=True)
    assert out["new"] == 1 and calls == []
    assert not (tmp_path / sync.MANIFEST).exists()
