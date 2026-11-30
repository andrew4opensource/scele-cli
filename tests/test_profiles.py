"""Named profiles keep separate tokens side by side."""

import pytest
from click.testing import CliRunner

from scele import config
from scele.cli import main


@pytest.fixture(autouse=True)
def _tmp_config(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "CONFIG_DIR", tmp_path)
    monkeypatch.setattr(config, "TOKEN_PATH", tmp_path / "token.json")
    monkeypatch.delenv("SCELE_PROFILE", raising=False)


def test_profiles_have_independent_tokens(monkeypatch):
    config.save_token("default-token", username="me")
    monkeypatch.setenv("SCELE_PROFILE", "alt")
    assert config.load_token() is None
    config.save_token("alt-token", username="other")
    assert config.load_token()["token"] == "alt-token"
    monkeypatch.delenv("SCELE_PROFILE")
    assert config.load_token()["token"] == "default-token"
    assert config.list_profiles() == ["default", "alt"]


def test_clear_auth_only_touches_the_active_profile(monkeypatch):
    config.save_token("default-token")
    monkeypatch.setenv("SCELE_PROFILE", "alt")
    config.save_token("alt-token")
    config.clear_auth()
    assert config.load_token() is None
    assert config.load_token("default")["token"] == "default-token"


def test_invalid_profile_names_are_rejected():
    assert not config.valid_profile("../evil")
    with pytest.raises(ValueError):
        config.token_path("../evil")
    result = CliRunner().invoke(main, ["--profile", "../evil", "profiles"])
    assert result.exit_code != 0


def test_profiles_command_lists_accounts(monkeypatch):
    config.save_token("t", username="me")
    monkeypatch.setenv("SCELE_PROFILE", "alt")
    config.save_token("t2", username="other")
    result = CliRunner().invoke(main, ["-c", "profiles"])
    assert result.exit_code == 0
    assert '"name":"alt","active":true,"username":"other"' in result.output
    assert '"name":"default","active":false,"username":"me"' in result.output
