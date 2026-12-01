import contextlib
import io
import json
import sys

import click

from . import __version__

PROTOCOL_VERSION = "2024-11-05"

NEVER = {"login", "logout", "update", "skill", "tui", "ui", "watch", "alias", "mcp", "completion"}
WRITES = {"enrol", "subscribe", "post", "reply", "submit", "sync", "download"}


def _prop(param: click.Parameter) -> dict:
    t = param.type
    if isinstance(t, click.Choice):
        prop: dict = {"type": "string", "enum": list(t.choices)}
    elif isinstance(t, click.types.IntParamType):
        prop = {"type": "integer"}
    elif isinstance(t, click.types.FloatParamType):
        prop = {"type": "number"}
    elif getattr(param, "is_flag", False):
        prop = {"type": "boolean"}
    else:
        prop = {"type": "string"}
    if getattr(param, "multiple", False) or getattr(param, "nargs", 1) == -1:
        prop = {"type": "array", "items": prop}
    desc = getattr(param, "help", None)
    if desc:
        prop["description"] = desc
    return prop


def tool_name(command: str) -> str:
    return "scele_" + command.replace("-", "_")


def tool_defs(group: click.Group, allow_writes: bool = False) -> dict[str, dict]:
    from .schema import EXAMPLES

    defs: dict[str, dict] = {}
    for name, cmd in sorted(group.commands.items()):
        if name in NEVER or (name in WRITES and not allow_writes):
            continue
        props, required = {}, []
        for p in cmd.params:
            if p.name in ("yes", "help"):
                continue
            props[p.name] = _prop(p)
            if getattr(p, "required", False):
                required.append(p.name)
        summary = (cmd.help or "").strip().split("\n")[0]
        defs[tool_name(name)] = {
            "command": cmd,
            "spec": {
                "name": tool_name(name),
                "description": f"{summary} (CLI: {EXAMPLES.get(name, 'scele ' + name)})",
                "inputSchema": {"type": "object", "properties": props, "required": required},
            },
        }
    return defs


def build_argv(command: click.Command, args: dict, allow_writes: bool) -> list[str]:
    opts: list[str] = []
    positional: list[str] = []
    for p in command.params:
        if p.name == "yes":
            if allow_writes:
                opts.append("--yes")
            continue
        if p.name not in args or args[p.name] is None:
            continue
        value = args[p.name]
        if isinstance(p, click.Argument):
            positional += [str(v) for v in value] if isinstance(value, list) else [str(value)]
            continue
        flag = max(p.opts, key=len)
        if getattr(p, "is_flag", False):
            if value:
                opts.append(flag)
        elif isinstance(value, list):
            for v in value:
                opts += [flag, str(v)]
        else:
            opts += [flag, str(value)]
    return opts + (["--"] + positional if positional else [])


def call_tool(group: click.Group, defs: dict, name: str, args: dict,
              allow_writes: bool = False) -> dict:
    if name not in defs:
        return {"isError": True, "content": [{"type": "text", "text": f"unknown tool {name}"}]}
    command = defs[name]["command"]
    argv = ["-c", command.name, *build_argv(command, args or {}, allow_writes)]
    out, err = io.StringIO(), io.StringIO()
    code = 0
    real_stdin, sys.stdin = sys.stdin, io.StringIO("")
    try:
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                group.main(args=argv, standalone_mode=False, prog_name="scele")
            except SystemExit as e:
                code = e.code if isinstance(e.code, int) else 1
            except click.ClickException as e:
                err.write(json.dumps({"ok": False, "error": "request_failed",
                                      "message": e.format_message()}))
                code = 1
            except click.Abort:
                err.write(json.dumps({"ok": False, "error": "request_failed",
                                      "message": "aborted"}))
                code = 1
            except Exception as e:  # noqa: BLE001 - a tool failure must not end the server
                err.write(json.dumps({"ok": False, "error": "request_failed",
                                      "message": f"{type(e).__name__}: {e}"}))
                code = 1
    finally:
        sys.stdin = real_stdin
    text = out.getvalue().strip() if code == 0 else (err.getvalue().strip() or out.getvalue().strip())
    return {"isError": code != 0, "content": [{"type": "text", "text": text or "(no output)"}]}


def handle(group: click.Group, defs: dict, msg: dict, allow_writes: bool) -> dict | None:
    method, mid = msg.get("method"), msg.get("id")
    if mid is None:
        return None
    params = msg.get("params")
    if params is not None and not isinstance(params, dict):
        return _error(mid, -32602, "params must be an object")
    params = params or {}
    if method == "initialize":
        result = {
            "protocolVersion": params.get("protocolVersion", PROTOCOL_VERSION),
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "scele", "version": __version__},
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [d["spec"] for d in defs.values()]}
    elif method == "tools/call":
        arguments = params.get("arguments")
        if arguments is not None and not isinstance(arguments, dict):
            return _error(mid, -32602, "arguments must be an object")
        result = call_tool(group, defs, str(params.get("name", "")), arguments or {},
                           allow_writes)
    else:
        return _error(mid, -32601, f"method not found: {method}")
    return {"jsonrpc": "2.0", "id": mid, "result": result}


def _error(mid, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}


def serve(group: click.Group, allow_writes: bool = False, stdin=None, stdout=None) -> None:
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    defs = tool_defs(group, allow_writes)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            reply = _error(None, -32700, "parse error")
        else:
            try:
                reply = handle(group, defs, msg, allow_writes) if isinstance(msg, dict) else None
            except Exception as e:  # noqa: BLE001 - one bad request must not end the server
                reply = _error(msg.get("id"), -32603, f"internal error: {type(e).__name__}")
        if reply is not None:
            stdout.write(json.dumps(reply) + "\n")
            stdout.flush()
