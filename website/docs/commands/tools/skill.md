---
icon: lucide/wrench
---

# `scele skill`

Install or manage the scele agent skill for Claude Code and AI agents.

`skill` copies `SKILL.md` into the agent skills directory so an AI agent knows when and how to call `scele`. It does not need a login.

## Usage

``` bash
scele skill [-p | --dir <path>] [--uninstall]
```

## Options

| Flag | Type | Description |
| --- | --- | --- |
| `-p`, `--project` | flag | Install to repository scope (`.claude/skills/scele/`). |
| `--dir` | path | Install to a custom directory (`<path>/scele/`). |
| `--uninstall` | flag | Remove the installed skill. |

## Example

``` bash
scele skill --project
```

Returns:

``` text
ActionResult & {path: string, scope: string}
```

## Notes

- With no flag the skill is installed globally (`~/.claude/skills/scele/`).
- `scele update` refreshes an installed skill to the same release.
