from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path
from typing import Callable, Optional

PYTHON_NAME = re.compile(r"^pythonw?[\d.]*(\.exe)?$")
LAUNCHER_ARGV0 = "ARGV0"
PROC_SELF_EXE = "/proc/self/exe"


class UnusablePythonError(Exception):
    pass


def looks_like_python(path: Optional[str]) -> bool:
    return bool(path) and bool(PYTHON_NAME.match(re.split(r"[\\/]", path)[-1].lower()))


def real_interpreter(
    executable: Optional[str],
    proc_exe: str = PROC_SELF_EXE,
    which: Callable[[str], Optional[str]] = shutil.which,
) -> Optional[str]:
    if looks_like_python(executable):
        return executable
    if os.path.exists(proc_exe):
        target = os.path.realpath(proc_exe)
        if looks_like_python(target):
            return target
    found = which("python3")
    return found if looks_like_python(found) else None


def interpreter_help(executable: Optional[str]) -> str:
    return (
        f"Python reports its own path as {executable!r}, which is not a Python interpreter. "
        "A launcher (an AppImage such as Vicinae, an IDE terminal) rewrote it. "
        "Run Lucy from a plain terminal with the system Python: /usr/bin/python3 Lucy.py"
    )


def curses_help() -> str:
    return (
        "This Python has no curses module, which the Lucy menu needs. "
        "Use the system Python (/usr/bin/python3 Lucy.py) or install it: "
        "sudo apt install python3 (Debian/Ubuntu), brew install python (macOS)"
    )


def use_real_interpreter(env: Optional[dict] = None) -> str:
    env = os.environ if env is None else env
    env.pop(LAUNCHER_ARGV0, None)
    interpreter = real_interpreter(sys.executable)
    if not interpreter:
        raise UnusablePythonError(interpreter_help(sys.executable))
    sys.executable = interpreter
    return interpreter


def require_curses(curses_module) -> None:
    if curses_module is None and sys.platform != "win32":
        raise UnusablePythonError(curses_help())
