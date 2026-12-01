---
icon: lucide/wrench
---

# `scele ui`

Open SCELE in your browser (beta).

`ui` starts a local web server in the background and opens it in your browser: courses,
forums, assignments, deadlines, grades, the catalog and search. The server is reachable only
from your computer, and stops after two idle hours.

!!! note "Beta, from v0.4.0"

    Release installs download the web UI that matches their version the first time you run
    it. In a source checkout, build it once with `make ui` (needs Node.js).

## Usage

``` bash
scele ui [--port N] [--no-open] [--foreground]
scele ui status
scele ui stop [--all]
```

## Options

| Option | Effect |
| --- | --- |
| `--port N` | Listen on this port instead of a free one. |
| `--no-open` | Do not open a browser. |
| `--foreground` | Serve in this terminal until Ctrl+C. |
| `stop --all` | Stop the UI for every profile. |

## Example

``` bash
scele ui          # later: scele ui status, scele ui stop
```

## Output

![Output of scele ui](../../assets/commands/ui.png){ .cmd-shot }

Returns:

``` text
ui:     {ok, action, profile, pid, port, url, reused}
status: {ok, action, profile, running, pid?, port?, version?, url?}
stop:   {ok, action, stopped}
```

## Notes

- Each profile gets its own server. Running `scele ui` again reuses it.
- `url` carries a secret for this launch. Do not share it.

## See also

[tui](tui.md) · [courses](../courses/courses.md)
