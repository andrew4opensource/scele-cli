"""Course aliases and name-fragment resolution."""

import pytest
from click.testing import CliRunner

from scele import aliases, api, cli, config
from scele.models import Course
from scele.session import RequestFailedError


@pytest.fixture(autouse=True)
def _tmp_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)


def test_alias_round_trip_is_case_insensitive():
    aliases.set_alias("PBP", "4234")
    assert aliases.resolve("pbp") == "4234"
    aliases.remove("Pbp")
    assert aliases.resolve("pbp") is None


@pytest.mark.parametrize("name", ["1234", "", "-x", "a b"])
def test_alias_rejects_bad_names(name):
    with pytest.raises(aliases.AliasError):
        aliases.set_alias(name, "1")


def test_alias_requires_numeric_course():
    with pytest.raises(aliases.AliasError):
        aliases.set_alias("x", "abc")


class _S:
    pass


def _courses(monkeypatch):
    monkeypatch.setattr(api, "my_courses", lambda s: [
        Course(id="1", name="Pemrograman Berbasis Platform", url="", shortname="PBP"),
        Course(id="2", name="Pemrograman Lanjut", url="", shortname="Progjut"),
        Course(id="3", name="Dasar Pemrograman 2", url="", shortname="DDP2"),
    ])


def test_resolve_course_by_exact_shortname_and_fragment(monkeypatch):
    _courses(monkeypatch)
    assert api.resolve_course(_S(), "pbp") == "1"
    assert api.resolve_course(_S(), "berbasis") == "1"
    assert api.resolve_course(_S(), "dasar pemrograman") == "3"


def test_resolve_course_ambiguous_and_missing(monkeypatch):
    _courses(monkeypatch)
    with pytest.raises(RequestFailedError, match="several"):
        api.resolve_course(_S(), "pemrograman")
    with pytest.raises(RequestFailedError, match="no enrolled"):
        api.resolve_course(_S(), "kalkulus")


def test_cli_uses_alias_for_course_argument(monkeypatch):
    aliases.set_alias("pbp", "4234")
    seen = []
    monkeypatch.setattr(api, "grades", lambda s, cid: seen.append(cid) or [])
    result = CliRunner().invoke(cli.main, ["-c", "grades", "pbp"])
    assert result.exit_code == 0, result.output
    assert seen == ["4234"]


def test_logged_out_name_lookup_keeps_the_json_error_contract(monkeypatch):
    from scele.session import NotAuthenticatedError

    def boom(s, ref):
        raise NotAuthenticatedError("not authenticated; run `scele login`")

    monkeypatch.setattr(api, "resolve_course", boom)
    result = CliRunner().invoke(cli.main, ["-c", "grades", "pbp"])
    assert result.exit_code == 1
    assert '"error": "not_authenticated"' in result.output


def test_ambiguous_name_is_still_a_usage_error(monkeypatch):
    def amb(s, ref):
        raise api.CourseNotFoundError("matches several courses")

    monkeypatch.setattr(api, "resolve_course", amb)
    assert CliRunner().invoke(cli.main, ["grades", "pem"]).exit_code == 2


def test_alias_commands():
    runner = CliRunner()
    assert runner.invoke(cli.main, ["alias", "set", "pbp", "4234"]).exit_code == 0
    out = runner.invoke(cli.main, ["-c", "alias", "ls"]).output
    assert '"name":"pbp"' in out and '"course_id":"4234"' in out
    assert runner.invoke(cli.main, ["alias", "rm", "pbp"]).exit_code == 0
    assert runner.invoke(cli.main, ["-c", "alias", "ls"]).output.strip() == "[]"
