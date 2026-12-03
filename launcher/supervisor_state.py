import json
import os
import tempfile


SUPERVISOR_STAGE = "__supervisor__"
_SUPERVISOR_DEFAULT_STEPS = 4
_WIN_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_WIN_STILL_ACTIVE = 259
_WIN_ERROR_ACCESS_DENIED = 5
_SUPERVISOR_WAITING = "Starting control supervisor"


def win_pid_alive(pid, kernel32=None):
    import ctypes

    if kernel32 is None:
        kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(_WIN_PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return kernel32.GetLastError() == _WIN_ERROR_ACCESS_DENIED
    try:
        code = ctypes.c_ulong()
        if not kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return False
        return code.value == _WIN_STILL_ACTIVE
    finally:
        kernel32.CloseHandle(handle)


def pid_alive(pid):
    if not isinstance(pid, int) or pid <= 0:
        return False
    if os.name == "nt":
        return win_pid_alive(pid)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def _default_supervisor_state_file():
    uid = os.getuid() if hasattr(os, "getuid") else 0
    return os.path.join(tempfile.gettempdir(), f"lucy_control_state.{uid}")


def read_supervisor_state(path_template):
    path = os.path.expandvars(path_template)
    if "$" in path:
        path = _default_supervisor_state_file()
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("state"), str):
        return None
    if not pid_alive(data.get("supervisor_pid")):
        return None
    return data


def supervisor_stage(base, path_template):
    data = read_supervisor_state(path_template)
    if data is None:
        return False, {
            "index": base,
            "total": base + _SUPERVISOR_DEFAULT_STEPS,
            "label": _SUPERVISOR_WAITING,
        }
    state = data["state"]
    if state == "READY":
        return True, None

    def _int(key):
        value = data.get(key)
        return value if isinstance(value, int) and value >= 0 else 0

    total = _int("total") or _SUPERVISOR_DEFAULT_STEPS
    stage = {
        "index": base + min(_int("index"), total),
        "total": base + total,
        "label": str(data.get("label") or state.replace("_", " ").capitalize()),
    }
    reason = str(data.get("reason") or "")
    if state == "AWAITING_CALIBRATION":
        stage.update(kind="calibration", reason=reason)
    elif state == "FAULT":
        stage.update(kind="fault", reason=reason)
    elif state == "STOPPING":
        stage["label"] = "Restarting"
    elif state == "PREPARING":
        stage["label"] = "Preparing"
    elif state == "STOPPED":
        stage.update(index=base, label=_SUPERVISOR_WAITING)
    return False, stage
