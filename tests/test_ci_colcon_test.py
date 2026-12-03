import importlib.util
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _module():
    spec = importlib.util.spec_from_file_location("ci_colcon_test", ROOT / "scripts" / "ci_colcon_test.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_failure_dump_asks_colcon_for_verbose_results_with_options_it_accepts(monkeypatch, tmp_path):
    module = _module()
    calls = []
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module.subprocess, "run", lambda cmd, **kw: calls.append(cmd))
    module.dump_failure_logs()
    assert calls == [["colcon", "test-result", "--verbose"]]


def test_failure_dump_prints_the_failing_test_log(monkeypatch, tmp_path, capsys):
    module = _module()
    log = tmp_path / "log" / "test_1" / "pkg" / "stdout.log"
    log.parent.mkdir(parents=True)
    log.write_text("1: FAILED test/test_x.py::test_y - AssertionError\n")
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0))
    module.dump_failure_logs()
    assert "test_x.py::test_y - AssertionError" in capsys.readouterr().out
