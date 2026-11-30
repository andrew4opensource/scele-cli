"""Every command is documented where agents and humans look for it."""

from pathlib import Path

from scele.cli import main

ROOT = Path(__file__).resolve().parents[1]
UNDOCUMENTED_PAGES = {"skill", "update"}
NOT_IN_SKILL = {"skill"}


def _commands():
    return sorted(main.commands)


def test_every_command_has_a_website_page_and_nav_entry():
    pages = {p.stem for p in (ROOT / "website" / "docs" / "commands").rglob("*.md")}
    nav = (ROOT / "website" / "zensical.toml").read_text(encoding="utf-8")
    index = (ROOT / "website" / "docs" / "commands" / "index.md").read_text(encoding="utf-8")
    for name in _commands():
        if name in UNDOCUMENTED_PAGES:
            continue
        assert name in pages, f"no website page for `{name}`"
        assert f'"{name}" =' in nav, f"`{name}` missing from website/zensical.toml nav"
        assert f"[`{name}`]" in index, f"`{name}` missing from website/docs/commands/index.md"


def test_every_command_is_in_the_skill_agents_and_readme_docs():
    skill = (ROOT / "skills" / "scele" / "SKILL.md").read_text(encoding="utf-8")
    bak = (ROOT / "AGENTS.md.bak").read_text(encoding="utf-8")
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in _commands():
        if name in NOT_IN_SKILL:
            continue
        assert f"`{name}" in skill or f"scele {name}" in skill, f"`{name}` not in SKILL.md"
        assert f"`{name}" in bak or f"scele {name}" in bak, f"`{name}` not in AGENTS.md.bak"
        assert f"scele {name}" in readme or name in ("login", "logout"), \
            f"`{name}` not in README.md"
