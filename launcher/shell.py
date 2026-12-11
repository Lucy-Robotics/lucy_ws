"""Shell command execution, Pixi wrapping, and async runners."""

import os
import re
import shlex
import shutil
import subprocess
import threading

import components

from .constants import (
    DDS_ENV_SCRIPT,
    GUI_ENV_KEYS,
    INSTANCE_ENV_KEYS,
    NIX_GL_ENV_SCRIPT,
    TMUX_SESSION,
    WORKSPACE_ROOT,
)
from .process import _schedule_orphan_cleanup


def _gui_env_exports() -> str:
    parts = []
    for key in GUI_ENV_KEYS + INSTANCE_ENV_KEYS:
        val = os.environ.get(key)
        if val:
            parts.append(f"export {key}={shlex.quote(val)}")
    return "; ".join(parts)


def _nix_gl_source() -> str:
    """Source hook for host GL (Jetson Tegra / NixOS Mesa) before Pixi conda GL."""
    if os.environ.get("LUCY_NIX_GL", "auto").lower() in ("0", "false", "no", "off"):
        return ""
    if not NIX_GL_ENV_SCRIPT.is_file():
        return ""
    return f"source {shlex.quote(str(NIX_GL_ENV_SCRIPT))}; "


def _dds_source() -> str:
    """Source hook for DDS discovery: localhost-only unicast where multicast is
    blocked (macOS Local Network permission), configurable via .env."""
    if not DDS_ENV_SCRIPT.is_file():
        return ""
    return f"source {shlex.quote(str(DDS_ENV_SCRIPT))}; "


def _env_prelude() -> str:
    """Env fixups sourced inside `pixi run`, immediately before the command.

    Sourced in the innermost shell so the exports reach the launched process."""
    return _dds_source() + _nix_gl_source()


def _pixi_workspace_script(user_cmd: str) -> str:
    """Shell script body: workspace root + Pixi env (RoboStack + colcon overlay).

    The inner shell is deliberately NOT a login shell. On macOS /etc/profile runs
    path_helper, which rebuilds PATH with /usr/local/bin and friends in front, so
    a login shell demotes the Pixi env below whatever Python is installed system
    wide. Anything with a `#!/usr/bin/env python3` shebang — rosbridge_websocket
    among them — then runs under that interpreter instead of Pixi's, and rclpy's
    compiled extension is built for exactly one CPython minor version:

        _rclpy_pybind11.cpython-312-darwin.so

    Under any other version the import fails with "No module named
    'rclpy._rclpy_pybind11'". It only appears to work when the system Python
    happens to match Pixi's. `bash -c` keeps Pixi's PATH ordering intact."""
    user_cmd = user_cmd.strip()
    prelude = _env_prelude()
    pixi_run = f"pixi run -e {components.pixi_env(components.load(WORKSPACE_ROOT))}"
    if user_cmd.startswith("pixi run "):
        pixi_part = pixi_run + user_cmd[len("pixi run"):]
    elif user_cmd.startswith("pixi "):
        pixi_part = user_cmd
    elif prelude or any(op in user_cmd for op in (";", "&&", "||", "|", "&")):
        pixi_part = f"{pixi_run} -- bash -c {shlex.quote(prelude + user_cmd)}"
    elif user_cmd.startswith("ros2 "):
        pixi_part = f"{pixi_run} -- bash -c {shlex.quote(prelude + user_cmd)}"
    else:
        pixi_part = f"{pixi_run} -- {user_cmd}"
    body = f"cd {WORKSPACE_ROOT} && {pixi_part}"
    exports = _gui_env_exports()
    if exports:
        body = f"{exports}; {body}"
    return body


def _tmux_new_pixi_window(
    window: str, user_cmd: str, remain_on_exit: bool = False
) -> str:
    """Open a tmux window that runs user_cmd inside pixi run (tmux panes don't inherit pixi)."""
    pixi_bin = os.path.dirname(shutil.which("pixi") or os.path.expanduser("~/.pixi/bin/pixi"))
    script = f'export PATH={shlex.quote(pixi_bin)}:"$PATH"; {_pixi_workspace_script(user_cmd)}'
    inner = f"bash -lc {shlex.quote(script)}"
    cmd = f"tmux new-window -d -t {TMUX_SESSION} -n {window} {inner}"
    if remain_on_exit:
        cmd += f"; tmux set-window-option -t {TMUX_SESSION}:{window} remain-on-exit on"
    return cmd


def _complex_package_start(pkg) -> str:
    """Legacy complex {start,stop,is_running} entries — route through Pixi when possible."""
    if pkg.id == "control_panel":
        return _tmux_new_pixi_window(
            "control_panel", "pixi run panel-dev", remain_on_exit=True
        )
    return pkg.command["start"]


def run_shell_command(cmd, capture_output=False):
    if capture_output:
        return (
            subprocess.run(cmd, shell=True, capture_output=True, text=True).returncode
            == 0
        )
    subprocess.run(cmd, shell=True)


def run_shell_command_async(cmd, *, schedule_cleanup=False):
    """Fire a shell command without blocking the UI (daemon thread reaps the child).

    Used for stops so the TUI can show STOPPING while a slow shutdown runs.
    When schedule_cleanup is True, a debounced orphan cleanup runs afterward."""

    def _target():
        try:
            if cmd:
                subprocess.run(cmd, shell=True, check=False)
        except Exception:
            pass
        if schedule_cleanup:
            _schedule_orphan_cleanup()

    threading.Thread(target=_target, daemon=True).start()


def run_teardown_async(teardown_fn):
    """Run a tmux stop callable without blocking the UI; debounced orphan cleanup after."""

    def _target():
        try:
            teardown_fn()
        finally:
            _schedule_orphan_cleanup()

    threading.Thread(target=_target, daemon=True).start()


def tmux_window_snapshot():
    """Live window names and {window: exit status of its dead pane}.

    One query for all packages; asking per package cost a shell, a tmux client
    and a grep each.
    """
    out = subprocess.run(
        f"tmux list-panes -s -t {TMUX_SESSION} "
        "-F '#{window_name}:#{pane_dead}:#{pane_dead_status}' 2>/dev/null",
        shell=True,
        capture_output=True,
        text=True,
    ).stdout
    windows = set()
    dead = {}
    for line in out.splitlines():
        parts = line.strip().split(":")
        if len(parts) < 2:
            continue
        name, is_dead, status = parts[0], parts[1], parts[2] if len(parts) > 2 else ""
        windows.add(name)
        if is_dead == "1" and name not in dead:
            try:
                dead[name] = int(status)
            except ValueError:
                dead[name] = -1  # signal death reports no status; treat as a crash
    return windows, dead


_LAUNCH_PREFIX = re.compile(r"^\[[^\]]+\]\s*")


def pick_crash_line(text):
    """The operator-facing line from a pane or a one-line error file.

    A launch log mixes the failure with everything that kept running afterward.
    Prefer the process's own message ("Failed to ...") over the launcher's
    "[ERROR] ... process has died" wrapper. A file that is already one line is
    that message, so it is returned as written."""
    rows = []
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw:
            continue
        rows.append((_LAUNCH_PREFIX.sub("", raw, count=1).strip(), raw))
    if not rows:
        return ""
    if len(rows) == 1:
        return rows[0][0]

    best = ""
    best_rank = 0
    for stripped, raw in rows:
        low = stripped.lower()
        if "relaunch lucy" in low or low.startswith("disconnect and reconnect "):
            rank = 4
        elif (
            low.startswith("failed to ")
            or low.startswith("error:")
            or low.startswith("usage:")
        ):
            rank = 3
        elif "panicked at" in low:
            rank = 2
        elif raw.startswith("[ERROR]") or stripped.startswith("[ERROR]"):
            rank = 1
        else:
            rank = 0
        if rank and rank >= best_rank:
            best_rank = rank
            best = stripped
    return best


def pane_crash_message(window):
    """Last operator-facing error currently visible in a tmux window."""
    if not window:
        return ""
    target = shlex.quote(f"{TMUX_SESSION}:{window}")
    out = subprocess.run(
        f"tmux capture-pane -p -t {target} -S -300 2>/dev/null",
        shell=True,
        capture_output=True,
        text=True,
    ).stdout
    return pick_crash_line(out)


def _pane_exit_status(pkg_id):
    """Exit code of the package's dead tmux pane, or None if it isn't dead.
    remain-on-exit keeps the dead pane (and its output) so we can read the code:
    0 is a clean exit (STOPPED), anything else (incl. signal death) a crash (CRASHED)."""
    out = subprocess.run(
        f"tmux list-panes -t {TMUX_SESSION}:{pkg_id} -F '#{{pane_dead}}:#{{pane_dead_status}}' 2>/dev/null",
        shell=True,
        capture_output=True,
        text=True,
    ).stdout
    for line in out.splitlines():
        dead, _, status = line.strip().partition(":")
        if dead == "1":
            try:
                return int(status)
            except ValueError:
                return -1  # signal death reports no status; treat as a crash
    return None
