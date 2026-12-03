import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from host import interpreter  # noqa: E402

APPIMAGE = "/home/user/Documents/VICINAE/Vicinae-x86_64.AppImage"


def no_python3(_name):
    return None


def test_a_real_python_executable_is_kept():
    assert interpreter.real_interpreter("/usr/bin/python3.12", "/missing", no_python3) == \
        "/usr/bin/python3.12"


def test_windows_pythonw_is_kept():
    assert interpreter.looks_like_python(r"C:\Python312\pythonw.exe")


def test_an_appimage_path_is_replaced_by_the_process_interpreter(tmp_path):
    python_binary = tmp_path / "python3.12"
    python_binary.write_text("")
    proc_exe = tmp_path / "exe"
    proc_exe.symlink_to(python_binary)
    assert interpreter.real_interpreter(APPIMAGE, str(proc_exe), no_python3) == \
        str(python_binary.resolve())


def test_python3_on_path_is_used_without_proc_self_exe():
    assert interpreter.real_interpreter(APPIMAGE, "/missing", lambda _: "/usr/bin/python3") == \
        "/usr/bin/python3"


def test_no_interpreter_is_found_when_nothing_looks_like_python():
    assert interpreter.real_interpreter(APPIMAGE, "/missing", lambda _: APPIMAGE) is None


def test_use_real_interpreter_fixes_sys_executable_and_drops_argv0(monkeypatch):
    monkeypatch.setattr(interpreter.sys, "executable", APPIMAGE)
    monkeypatch.setattr(interpreter, "real_interpreter", lambda _: "/usr/bin/python3")
    env = {"ARGV0": APPIMAGE, "HOME": "/home/user"}
    assert interpreter.use_real_interpreter(env) == "/usr/bin/python3"
    assert interpreter.sys.executable == "/usr/bin/python3"
    assert env == {"HOME": "/home/user"}


def test_use_real_interpreter_tells_how_to_run_lucy_when_no_python_is_found(monkeypatch):
    monkeypatch.setattr(interpreter.sys, "executable", APPIMAGE)
    monkeypatch.setattr(interpreter, "real_interpreter", lambda _: None)
    with pytest.raises(interpreter.UnusablePythonError, match="/usr/bin/python3 Lucy.py"):
        interpreter.use_real_interpreter({})


def test_a_python_without_curses_is_refused_with_a_fix(monkeypatch):
    monkeypatch.setattr(interpreter.sys, "platform", "linux")
    with pytest.raises(interpreter.UnusablePythonError, match="no curses module"):
        interpreter.require_curses(None)


def test_windows_does_not_need_curses(monkeypatch):
    monkeypatch.setattr(interpreter.sys, "platform", "win32")
    interpreter.require_curses(None)
