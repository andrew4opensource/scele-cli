---
icon: lucide/wrench
---

# `scele update`

Update scele to the latest release, or to VERSION.

`update` reinstalls scele using the method it was installed with (binary, pipx, pip or npm), then refreshes any installed copy of the agent skill. A source checkout is refused with a `git pull` hint.

## Usage

``` bash
scele update [VERSION] [--check] [--force]
```

## Options

| Flag | Type | Description |
| --- | --- | --- |
| `--check` | flag | Only report the current and target versions. |
| `--force` | flag | Reinstall even if already on the target version. |

## Example

``` bash
scele update --check
```

Returns:

``` text
ActionResult & {method: string, current: string, target: string, updated: bool, update_available?: bool, pending?: bool, skill_updated?: string[], skill_error?: string}
```

## Notes

- Installer output goes to stderr; stdout stays a single JSON document.
- On Windows the binary update is handed to a detached process, since a running `scele.exe` cannot be replaced (`pending`).
- A skill refresh failure is reported in `skill_error` and never fails the update.
