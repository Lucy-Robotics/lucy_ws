import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = "C:\\lucy_ws"
ENV_LIB = "C:\\lucy_ws\\.pixi\\envs\\default\\Library\\lib"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def orphans():
    return _load("orphan_nodes")


def test_only_workspace_nodes_whose_parent_died_are_reaped(orphans):
    processes = [
        (10, 1, "pixi run core"),
        (11, 10, f"python {WORKSPACE}\\scripts\\pixi_lucy_launch.py"),
        (20, 999, f'"{ENV_LIB}\\..\\..\\python.exe" "{ENV_LIB}\\rosbridge_server\\rosbridge_websocket"'),
        (21, 998, f"{WORKSPACE}\\install\\lib\\lucy_control_supervisor\\control_supervisor_node.exe"),
        (22, 11, f"{WORKSPACE}\\install\\lib\\lucy_config_pipeline\\config_pipeline_node.exe"),
        (23, 997, f"python {WORKSPACE}\\scripts\\some_tool.py"),
        (24, 996, "C:\\other_ws\\install\\lib\\pkg\\node.exe"),
    ]
    assert orphans.orphaned_node_pids(processes, WORKSPACE) == [20, 21]


def test_workspace_path_matches_regardless_of_case_and_slashes(orphans):
    assert orphans.runs_workspace_node("c:/LUCY_WS/install/lib/pkg/node.exe", WORKSPACE)


def test_windows_node_logs_end_in_crlf_so_ros2_launch_prints_them(monkeypatch):
    launcher = _load("pixi_lucy_launch")
    monkeypatch.delenv("RCUTILS_CONSOLE_OUTPUT_FORMAT", raising=False)
    monkeypatch.delenv("PYTHONUNBUFFERED", raising=False)
    launcher.apply_windows_log_output(windows=True)
    assert launcher.os.environ["RCUTILS_CONSOLE_OUTPUT_FORMAT"].endswith("{message}\r")
    assert launcher.os.environ["PYTHONUNBUFFERED"] == "1"


def test_user_log_format_is_kept(monkeypatch):
    launcher = _load("pixi_lucy_launch")
    monkeypatch.setenv("RCUTILS_CONSOLE_OUTPUT_FORMAT", "[{severity}] {message}")
    launcher.apply_windows_log_output(windows=True)
    assert launcher.os.environ["RCUTILS_CONSOLE_OUTPUT_FORMAT"] == "[{severity}] {message}"
