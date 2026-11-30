---
icon: lucide/plug
---

# `scele mcp`

Run an MCP server on stdio so AI clients can call scele commands as tools.

Every read-only command becomes a tool named `scele_<command>` (`scele_today`,
`scele_grade_summary`, ...). The tool list is generated from the CLI, so new commands appear
without extra work. Each call returns the command's normal JSON document.

## Usage

``` bash
scele mcp [--allow-writes]
```

## Options

| Flag | Type | Description |
| --- | --- | --- |
| `--allow-writes` | flag | Also expose `post`, `reply`, `submit`, `enrol`, `subscribe`, `sync` and `download`. |

## Client config

``` json
{ "mcpServers": { "scele": { "command": "scele", "args": ["mcp"] } } }
```

Run `scele login` once first; the server uses the stored token (and `SCELE_PROFILE` if set).

## Notes

- Never exposed: `login`, `logout`, `update`, `skill`, `tui`, `watch`, `alias`, `mcp`, `completion`.
- With `--allow-writes`, write tools run without the interactive prompt, so rely on your client's own tool-approval step.
- Argument values are passed after `--`, so a value like `--yes` is treated as text, never as a flag.
- A malformed request gets a JSON-RPC error and the server keeps running; tools cannot read the JSON-RPC input stream.
- It speaks newline-delimited JSON-RPC on stdout until stdin closes; it prints no single JSON document.

## See also

[`schema`](schema.md) · [`doctor`](doctor.md)
