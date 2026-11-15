"""Tests for how install.py surfaces the progress of a long install."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from types import SimpleNamespace

import install  # noqa: E402


def test_run_command_leaves_child_stdio_inherited(monkeypatch):
    """Capturing a child would hide git/ssh passphrase and host-key prompts,
    and would stop git and pixi reporting their own progress."""
    seen = {}

    def fake_run(command, cwd=None, check=False, **kwargs):
        seen.update(kwargs)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(install.subprocess, "run", fake_run)
    install.default_run_command(["git", "clone", "x", "y"])

    assert not {"stdout", "stderr", "stdin"} & set(seen)


def test_run_command_streams_child_output_live(capfd):
    install.default_run_command([sys.executable, "-c", "print('live output')"])
    assert "live output" in capfd.readouterr().out


def test_run_command_announcement_is_flushed(capfd):
    """The announcement flushes the whole stdout buffer, so log lines written
    before it stay in order ahead of the child's output when piped."""
    install.default_run_command([sys.executable, "-c", "pass"])
    assert "--- Running:" in capfd.readouterr().out


def test_clone_does_not_force_progress():
    """--progress only takes effect off a TTY, where its \\r frames garble
    line-based consumers such as Lucy-Setup.exe. git covers the TTY case."""
    commands = []

    def record(command, check=True, cwd=None):
        commands.append(command)
        return 0

    install.fetch_repo_git("foo", "git@example.com:foo.git", "dev", "/nonexistent/foo",
                           "install", record, lambda _msg: None)

    assert commands == [["git", "clone", "--filter=blob:none", "-b", "dev",
                         "git@example.com:foo.git", "/nonexistent/foo"]]


def test_setup_firmware_toolchain_skips_when_env_set(monkeypatch):
    calls = []

    def record(project_root, args, run_command):
        calls.append(args)
        return 0

    monkeypatch.setenv("LUCY_SKIP_FIRMWARE_SETUP", "1")
    monkeypatch.setattr(install, "pixi_run", record)
    install.setup_firmware_toolchain("/tmp/ws", lambda *a, **k: 0, log=lambda m: None)
    assert calls == []


def test_setup_firmware_toolchain_runs_pixi_task(monkeypatch):
    calls = []

    def record(project_root, args, run_command):
        calls.append(args)
        return 0

    monkeypatch.delenv("LUCY_SKIP_FIRMWARE_SETUP", raising=False)
    monkeypatch.setattr(install, "pixi_run", record)
    install.setup_firmware_toolchain("/tmp/ws", lambda *a, **k: 0, log=lambda m: None)
    assert calls == [["run", "firmware-setup"]]


def test_build_skips_panel_install_without_control_panel(tmp_path, monkeypatch):
    import components

    calls = []
    components.save(tmp_path, {**components.DEFAULTS, "visualisation": False, "control_panel": False})
    monkeypatch.setenv("LUCY_SKIP_FIRMWARE_SETUP", "1")
    monkeypatch.setattr(install, "ensure_macos_linker", lambda *a, **k: None)
    monkeypatch.setattr(install, "pixi_run", lambda root, args, run_command: calls.append(args) or 0)
    install.build_workspace(tmp_path, lambda *a, **k: 0, log=lambda m: None)
    assert calls == [["run", "build"]]


def test_firmware_toolchain_skipped_when_firmware_left_out(tmp_path, monkeypatch):
    import components

    calls = []
    components.save(tmp_path, {**components.DEFAULTS, "firmware": False})
    monkeypatch.delenv("LUCY_SKIP_FIRMWARE_SETUP", raising=False)
    monkeypatch.setattr(install, "pixi_run", lambda root, args, run_command: calls.append(args) or 0)
    install.setup_firmware_toolchain(tmp_path, lambda *a, **k: 0, log=lambda m: None)
    assert calls == []


def test_update_keeps_a_branch_that_only_exists_locally(tmp_path, monkeypatch):
    dest = tmp_path / "repo"
    (dest / ".git").mkdir(parents=True)
    commands = []
    monkeypatch.setattr(install, "run_quiet", lambda cmd, **_: SimpleNamespace(stdout="", returncode=1))
    logs = []
    install.fetch_repo_git("repo", "git@x:repo.git", "wip", str(dest), "update",
                           lambda cmd, check=True: commands.append(cmd) or 0, logs.append)
    assert not any("pull" in cmd for cmd in commands)
    assert "not on origin" in logs[-1]


def test_build_workspace_sets_up_firmware_toolchain_before_colcon(monkeypatch):
    calls = []

    def record(project_root, args, run_command):
        calls.append(args)
        return 0

    monkeypatch.delenv("LUCY_SKIP_FIRMWARE_SETUP", raising=False)
    monkeypatch.setattr(install, "pixi_run", record)
    monkeypatch.setattr(install, "ensure_macos_linker", lambda *a, **k: None)
    monkeypatch.setattr(install, "build_local_realsense_optional", lambda *a, **k: None)
    install.build_workspace("/tmp/ws", lambda *a, **k: 0, log=lambda m: None)
    assert calls.index(["run", "firmware-setup"]) < calls.index(["run", "build"])
