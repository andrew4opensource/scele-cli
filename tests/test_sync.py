from scele import api, sync
from scele.models import Course, Resource


def _resources(modified=1):
    return [
        Resource(cmid="10", name="Slides", type="resource", filename="w1.pdf", section="Week 1",
                 fileurl="https://x/webservice/pluginfile.php/1/a/w1.pdf", filesize=5,
                 modified=modified),
        Resource(cmid="11", name="Link", type="url", fileurl="https://example.org/page"),
    ]


def _setup(monkeypatch, tmp_path, calls, modified, overwrites=None):
    overwrites = [] if overwrites is None else overwrites
    monkeypatch.setattr(api, "my_courses",
                        lambda s: [Course(id="2", name="DDP2", url="", shortname="DDP2")])
    monkeypatch.setattr(api, "resources", lambda s, cid: _resources(modified))

    def fake_download(s, url, out_dir, progress=None, overwrite=False):
        calls.append(url)
        overwrites.append(overwrite)
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / "w1.pdf"
        if p.exists() and not overwrite:
            raise RuntimeError("already exists")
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
    calls, overwrites = [], []
    _setup(monkeypatch, tmp_path, calls, modified=1, overwrites=overwrites)
    sync.sync(object(), [], tmp_path)
    _setup(monkeypatch, tmp_path, calls, modified=2, overwrites=overwrites)
    out = sync.sync(object(), [], tmp_path)
    assert out["updated"] == 1 and len(calls) == 2 and out["errors"] == 0
    assert overwrites == [False, True]


def test_sync_never_overwrites_a_file_it_did_not_write(monkeypatch, tmp_path):
    calls = []
    _setup(monkeypatch, tmp_path, calls, modified=1)
    target = tmp_path / "DDP2" / "Week 1"
    target.mkdir(parents=True)
    (target / "w1.pdf").write_bytes(b"mine")
    out = sync.sync(object(), [], tmp_path)
    assert out["errors"] == 1 and out["new"] == 0
    assert (target / "w1.pdf").read_bytes() == b"mine"


def test_failing_course_does_not_lose_progress_on_the_others(monkeypatch, tmp_path):
    calls = []
    _setup(monkeypatch, tmp_path, calls, modified=1)
    monkeypatch.setattr(api, "my_courses", lambda s: [
        Course(id="2", name="A", url="", shortname="A"),
        Course(id="3", name="B", url="", shortname="B"),
    ])
    good = api.resources

    def flaky(s, cid):
        if cid == "2":
            raise RuntimeError("no access")
        return good(s, cid)

    monkeypatch.setattr(api, "resources", flaky)
    out = sync.sync(object(), [], tmp_path)
    assert out["ok"] is False and out["errors"] == 1 and out["new"] == 1
    assert (tmp_path / sync.MANIFEST).exists()
    assert sync.sync(object(), [], tmp_path)["unchanged"] == 1 and len(calls) == 1


def test_same_filename_in_different_subfolders_is_kept_apart(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(api, "my_courses",
                        lambda s: [Course(id="2", name="D", url="", shortname="DDP2")])
    monkeypatch.setattr(api, "resources", lambda s, cid: [
        Resource(cmid="10", name="F", type="folder", filename="s.pdf", section="W1", filesize=1,
                 fileurl=f"https://x/webservice/pluginfile.php/{p}/s.pdf", modified=1,
                 filepath=f"/{p}/")
        for p in ("a", "b")
    ])

    def fake_download(s, url, out_dir, progress=None, overwrite=False):
        calls.append(url)
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / "s.pdf"
        p.write_bytes(b"1")
        return p

    monkeypatch.setattr(api, "download", fake_download)
    sync.sync(object(), [], tmp_path)
    assert (tmp_path / "DDP2" / "W1" / "a" / "s.pdf").is_file()
    assert (tmp_path / "DDP2" / "W1" / "b" / "s.pdf").is_file()
    again = sync.sync(object(), [], tmp_path)
    assert again["unchanged"] == 2 and len(calls) == 2


def test_sync_dry_run_writes_nothing(monkeypatch, tmp_path):
    calls = []
    _setup(monkeypatch, tmp_path, calls, modified=1)
    out = sync.sync(object(), [], tmp_path, dry_run=True)
    assert out["new"] == 1 and calls == []
    assert not (tmp_path / sync.MANIFEST).exists()
