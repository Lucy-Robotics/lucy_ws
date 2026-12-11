import json
import os

from launcher import _stage_hint, get_pkg_status, Package
from launcher.state import _intended_running, _pkg_start_times


def _supervisor_pkg(monkeypatch, tmp_path, payload=None, *, raw=None, pid=None):
    path = tmp_path / "state.json"
    monkeypatch.setenv("LUCY_CONTROL_STATE_FILE", str(path))
    if raw is not None:
        path.write_text(raw)
    elif payload is not None:
        payload = {"supervisor_pid": os.getpid() if pid is None else pid, **payload}
        path.write_text(json.dumps(payload))
    monkeypatch.setattr("launcher.package.run_shell_command", lambda *a, **k: True)
    monkeypatch.setattr("launcher.package._pane_exit_status", lambda _id: None)
    pkg = Package(
        {
            "id": "core",
            "name": "Core",
            "type": "core",
            "readiness_stages": [
                {"label": "A", "check": "check-a"},
                {"label": "B", "check": "check-b"},
                {"supervisor_state": "${LUCY_CONTROL_STATE_FILE}"},
            ],
        },
        [],
    )
    return pkg


def _status(pkg):
    _intended_running.add("core")
    try:
        return get_pkg_status(pkg)
    finally:
        _intended_running.discard("core")
        _pkg_start_times.pop("core", None)


def test_supervisor_stage_is_kept_as_a_path_entry():
    from launcher.package import _readiness_stages

    assert _readiness_stages([{"supervisor_state": "${X}"}]) == [
        ("__supervisor__", "${X}")
    ]


def test_active_state_is_offset_by_the_preceding_stages(monkeypatch, tmp_path):
    pkg = _supervisor_pkg(
        monkeypatch,
        tmp_path,
        {
            "state": "STARTING_CM",
            "index": 2,
            "total": 4,
            "label": "Starting controller manager",
        },
    )
    assert pkg.ready is False
    assert pkg.stage == {"index": 4, "total": 6, "label": "Starting controller manager"}
    assert _stage_hint(pkg, _status(pkg)) == "4/6 Starting controller manager..."


def test_sim_path_has_its_own_total(monkeypatch, tmp_path):
    pkg = _supervisor_pkg(
        monkeypatch,
        tmp_path,
        {
            "state": "WAITING_SIM_CONTROLLERS",
            "index": 2,
            "total": 2,
            "label": "Waiting for Gazebo controllers",
        },
    )
    assert pkg.stage["index"] == 4 and pkg.stage["total"] == 4


def test_preparing_shows_the_base_with_a_label(monkeypatch, tmp_path):
    pkg = _supervisor_pkg(
        monkeypatch,
        tmp_path,
        {"state": "PREPARING", "index": 0, "total": 0, "label": "x"},
    )
    assert pkg.stage["index"] == 2 and pkg.stage["label"] == "Preparing"
    assert pkg.stage["total"] == 2 + 4


def test_stopping_reads_restarting(monkeypatch, tmp_path):
    pkg = _supervisor_pkg(
        monkeypatch,
        tmp_path,
        {"state": "STOPPING", "index": 0, "total": 4, "label": "Stopping"},
    )
    assert pkg.stage["label"] == "Restarting"


def test_ready_state_is_running(monkeypatch, tmp_path):
    pkg = _supervisor_pkg(
        monkeypatch, tmp_path, {"state": "READY", "index": 4, "total": 4}
    )
    assert pkg.ready is True and pkg.stage is None
    assert _status(pkg) == "running"


def test_awaiting_calibration_is_its_own_status_with_the_reason(monkeypatch, tmp_path):
    pkg = _supervisor_pkg(
        monkeypatch,
        tmp_path,
        {
            "state": "AWAITING_CALIBRATION",
            "index": 1,
            "total": 1,
            "label": "x",
            "reason": "calibrate wrist",
        },
    )
    assert pkg.ready is False
    assert (
        pkg.stage["kind"] == "calibration" and pkg.stage["reason"] == "calibrate wrist"
    )
    status = _status(pkg)
    assert status == "calibration"
    assert _stage_hint(pkg, status) == "calibrate wrist"


def test_fault_is_failed_with_the_reason_even_past_the_timeout(monkeypatch, tmp_path):
    pkg = _supervisor_pkg(
        monkeypatch,
        tmp_path,
        {"state": "FAULT", "index": 2, "total": 4, "label": "x", "reason": "r" * 200},
    )
    assert pkg.stage["kind"] == "fault"
    _pkg_start_times["core"] = 0
    status = _status(pkg)
    assert status == "failed"
    hint = _stage_hint(pkg, status)
    assert len(hint) <= 80 and hint.endswith("...")


def test_dead_supervisor_pid_reads_as_absent(monkeypatch, tmp_path):
    pkg = _supervisor_pkg(
        monkeypatch,
        tmp_path,
        {"state": "READY", "index": 4, "total": 4},
        pid=2**22 + 12345,
    )
    assert pkg.ready is False
    assert pkg.stage["label"] == "Starting control supervisor"
    assert pkg.stage["index"] == 2


def test_missing_corrupt_or_partial_file_does_not_crash(monkeypatch, tmp_path):
    for raw in (None, "", "{not json", '{"state": "READ', "[]", '{"state": 3}'):
        pkg = _supervisor_pkg(monkeypatch, tmp_path, raw=raw)
        (tmp_path / "state.json").unlink(missing_ok=True)
        assert pkg.ready is False
        assert pkg.stage["label"] == "Starting control supervisor"


def test_unset_variable_falls_back_to_the_default_path(monkeypatch, tmp_path):
    monkeypatch.setenv("TMPDIR", str(tmp_path))
    monkeypatch.setattr("tempfile.tempdir", None)
    pkg = _supervisor_pkg(monkeypatch, tmp_path)
    monkeypatch.delenv("LUCY_CONTROL_STATE_FILE")
    uid = os.getuid() if hasattr(os, "getuid") else 0
    (tmp_path / f"lucy_control_state.{uid}").write_text(
        json.dumps({"state": "READY", "supervisor_pid": os.getpid()})
    )
    assert pkg._probe_stages() == (True, None)


class _FakeKernel32:
    def __init__(self, handle=1, last_error=0, exit_code=259, ok=1):
        self.handle, self.err, self.exit_code, self.ok = (
            handle,
            last_error,
            exit_code,
            ok,
        )
        self.closed = []

    def OpenProcess(self, access, inherit, pid):
        assert access == 0x1000 and inherit is False
        return self.handle

    def GetLastError(self):
        return self.err

    def GetExitCodeProcess(self, handle, ref):
        ref._obj.value = self.exit_code
        return self.ok

    def CloseHandle(self, handle):
        self.closed.append(handle)


def test_windows_pid_liveness_with_a_fake_kernel32():
    from launcher.supervisor_state import win_pid_alive

    k = _FakeKernel32()
    assert win_pid_alive(42, k) is True and k.closed == [1]
    k = _FakeKernel32(exit_code=0)
    assert win_pid_alive(42, k) is False and k.closed == [1]
    assert win_pid_alive(42, _FakeKernel32(handle=0, last_error=5)) is True
    assert win_pid_alive(42, _FakeKernel32(handle=0, last_error=87)) is False


def test_pid_alive_picks_the_windows_helper_on_nt(monkeypatch):
    import launcher.supervisor_state as supervisor_state

    monkeypatch.setattr(supervisor_state.os, "name", "nt")
    monkeypatch.setattr(supervisor_state, "win_pid_alive", lambda pid: pid == 7)
    assert (
        supervisor_state.pid_alive(7) is True and supervisor_state.pid_alive(8) is False
    )
    monkeypatch.setattr(supervisor_state.os, "name", "posix")
    assert supervisor_state.pid_alive(os.getpid()) is True
