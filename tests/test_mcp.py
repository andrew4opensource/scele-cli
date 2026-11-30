"""The MCP server derives its tools from the CLI and keeps writes opt-in."""

import io
import json

from scele import api, mcp
from scele.cli import main


def _rpc(allow_writes, *messages):
    stdin = io.StringIO("".join(json.dumps(m) + "\n" for m in messages))
    stdout = io.StringIO()
    mcp.serve(main, allow_writes, stdin=stdin, stdout=stdout)
    return [json.loads(line) for line in stdout.getvalue().splitlines()]


def test_initialize_and_tool_list_are_read_only_by_default():
    out = _rpc(False,
               {"jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2025-03-26"}},
               {"jsonrpc": "2.0", "method": "notifications/initialized"},
               {"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert len(out) == 2
    assert out[0]["result"]["protocolVersion"] == "2025-03-26"
    names = {t["name"] for t in out[1]["result"]["tools"]}
    assert {"scele_courses", "scele_today", "scele_grade_summary", "scele_search"} <= names
    for hidden in ("scele_submit", "scele_post", "scele_login", "scele_watch", "scele_mcp",
                   "scele_sync"):
        assert hidden not in names


def test_allow_writes_exposes_write_tools():
    out = _rpc(True, {"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
    names = {t["name"] for t in out[0]["result"]["tools"]}
    assert {"scele_submit", "scele_post", "scele_sync"} <= names
    assert "scele_login" not in names
    submit = next(t for t in out[0]["result"]["tools"] if t["name"] == "scele_submit")
    assert "yes" not in submit["inputSchema"]["properties"]


def test_input_schema_reflects_arguments_and_options():
    defs = mcp.tool_defs(main)
    grades = defs["scele_grade_summary"]["spec"]["inputSchema"]
    assert grades["required"] == ["course_id"]
    assert grades["properties"]["target"]["type"] == "number"
    search = defs["scele_search"]["spec"]["inputSchema"]
    assert search["properties"]["query"] == {"type": "array", "items": {"type": "string"}}
    assert search["properties"]["with_forums"]["type"] == "boolean"


def test_build_argv_puts_positionals_after_double_dash():
    cmd = main.commands["search"]
    argv = mcp.build_argv(cmd, {"query": ["--yes", "rekursi"], "with_forums": True}, False)
    assert argv == ["--forums", "--", "--yes", "rekursi"]


def test_tool_call_runs_the_command_and_returns_its_json(monkeypatch):
    monkeypatch.setattr(api, "my_courses", lambda s: [])
    monkeypatch.setattr("scele.cli._session", lambda ctx: object())
    out = _rpc(False, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "scele_courses", "arguments": {}}})
    result = out[0]["result"]
    assert result["isError"] is False
    assert json.loads(result["content"][0]["text"]) == []


def test_tool_call_reports_cli_errors():
    out = _rpc(False, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "scele_grade_summary", "arguments": {}}})
    assert out[0]["result"]["isError"] is True


def test_malformed_params_get_an_error_and_the_server_keeps_going():
    out = _rpc(False,
               {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": ["x"]},
               {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": "scele_courses", "arguments": "x"}},
               {"jsonrpc": "2.0", "id": 3, "method": "ping"})
    assert out[0]["error"]["code"] == -32602 and out[1]["error"]["code"] == -32602
    assert out[2]["result"] == {}


def test_unexpected_exception_becomes_an_internal_error(monkeypatch):
    monkeypatch.setattr(mcp, "call_tool", lambda *a, **k: 1 / 0)
    out = _rpc(False,
               {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                "params": {"name": "scele_courses", "arguments": {}}},
               {"jsonrpc": "2.0", "id": 2, "method": "ping"})
    assert out[0]["error"]["code"] == -32603 and out[1]["result"] == {}


def test_a_tool_cannot_read_the_json_rpc_stream(monkeypatch):
    seen = []
    monkeypatch.setattr(api, "my_courses", lambda s: [])
    monkeypatch.setattr("scele.cli._session", lambda ctx: object())
    import sys
    real = sys.stdin
    monkeypatch.setattr(api, "courses_in_category", lambda s, c: seen.append(sys.stdin.read()) or [])
    out = _rpc(False, {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                       "params": {"name": "scele_category", "arguments": {"category_id": "1"}}})
    assert out[0]["result"]["isError"] is False
    assert seen == [""] and sys.stdin is real


def test_unknown_method_and_bad_json():
    stdin = io.StringIO('not json\n{"jsonrpc":"2.0","id":9,"method":"nope"}\n')
    stdout = io.StringIO()
    mcp.serve(main, stdin=stdin, stdout=stdout)
    first, second = (json.loads(x) for x in stdout.getvalue().splitlines())
    assert first["error"]["code"] == -32700 and second["error"]["code"] == -32601
