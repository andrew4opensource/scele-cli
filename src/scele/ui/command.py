"""The `scele ui` command group."""

import signal
import sys
import threading
import webbrowser

import click

from .. import config
from ..output import emit, fail
from ..session import RequestFailedError
from . import assets, daemon
from .server import UIServer


def _out(ctx, data: dict) -> None:
    root = ctx.find_root().obj
    emit(data, fmt=root["format"], compact=root["compact"])


def _guard(fn):
    try:
        return fn()
    except RequestFailedError as e:
        fail(str(e), code="request_failed")
    except (OSError, ValueError) as e:
        fail(f"{type(e).__name__}: {e}", code="request_failed")


def _report(action: str, state: dict, reused: bool) -> dict:
    return {"ok": True, "action": action, "profile": daemon.profile_name(), "pid": state["pid"],
            "port": state["port"], "url": daemon.launch_url(state), "reused": reused}


def _bind(port: int) -> UIServer:
    try:
        return UIServer(assets.locate(), port)
    except OSError as e:
        raise RequestFailedError(f"cannot listen on port {port}: {e.strerror or e}") from e


def _serve(server: UIServer, on_ready=None) -> None:
    profile = daemon.profile_name()
    daemon.write_state(profile, server.port, server.secret)
    if threading.current_thread() is threading.main_thread():
        signal.signal(signal.SIGTERM, lambda *_: server.request_shutdown())
    server.watch_idle()
    try:
        if on_ready:
            on_ready()
        server.serve_forever(poll_interval=0.2)
    except KeyboardInterrupt:
        print("stopping", file=sys.stderr)
    finally:
        server.server_close()
        daemon.remove_state(profile, server.secret)


@click.group("ui", invoke_without_command=True, context_settings={"help_option_names": ["-h", "--help"]})
@click.option("--port", type=click.IntRange(1, 65535), help="Listen on this port instead of a free one.")
@click.option("--no-open", is_flag=True, help="Do not open a browser.")
@click.option("--foreground", is_flag=True, help="Serve in this terminal until Ctrl+C.")
@click.pass_context
def ui(ctx, port, no_open, foreground):
    """Open SCELE in your browser (beta).

    Starts a local web server in the background, reachable only from this computer.
    It stops after two idle hours, or with `scele ui stop`.
    """
    if ctx.invoked_subcommand:
        if port or no_open or foreground:
            raise click.UsageError("--port, --no-open and --foreground go with `scele ui` itself")
        return

    def open_browser(url: str) -> None:
        if not no_open and not webbrowser.open(url):
            print("Could not open a browser; open the url above yourself.", file=sys.stderr)

    if foreground:
        def run():
            daemon.stop(daemon.profile_name())
            server = _bind(port or 0)

            def ready():
                state = daemon.read_state(daemon.profile_name())
                _out(ctx, _report("ui", state, False))
                sys.stdout.flush()
                open_browser(server.launch_url)
            _serve(server, ready)
        _guard(run)
        return

    state, reused = _guard(lambda: daemon.start(port or 0))
    _out(ctx, _report("ui", state, reused))
    open_browser(daemon.launch_url(state))


@ui.command("status")
@click.pass_context
def status(ctx):
    """Report whether the UI is running for this profile."""
    state = _guard(lambda: daemon.running(daemon.profile_name()))
    result = {"ok": True, "action": "ui-status", "profile": daemon.profile_name(), "running": bool(state)}
    if state:
        result.update(pid=state["pid"], port=state["port"], version=state["version"],
                      url=daemon.launch_url(state))
    _out(ctx, result)


@ui.command("stop")
@click.option("--all", "every", is_flag=True, help="Stop the UI for every profile.")
@click.pass_context
def stop(ctx, every):
    """Stop the background UI server."""
    def run():
        if every:
            return daemon.stop_all()
        name = daemon.profile_name()
        return [name] if daemon.stop(name) else []
    _out(ctx, {"ok": True, "action": "ui-stop", "stopped": _guard(run)})


@ui.command("_serve", hidden=True)
@click.option("--port", type=click.IntRange(0, 65535), default=0)
def serve_cmd(port):
    config.ensure_config_dir()
    _guard(lambda: _serve(_bind(port)))
