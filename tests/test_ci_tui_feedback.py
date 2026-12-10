import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import ci_tui_driver
import ci_tui_launch_test as launch_test
from ci_stack import CheckFailed


@pytest.fixture
def running_stack(monkeypatch):
    monkeypatch.setattr(launch_test, "status", lambda name: "RUNNING")
    monkeypatch.setattr(launch_test, "pids", lambda pattern: {1})
    monkeypatch.setattr(launch_test, "port_open", lambda port: True)
    monkeypatch.setattr(launch_test, "panel_serves", lambda: True)
    monkeypatch.setattr(ci_tui_driver.time, "sleep", lambda seconds: None)


def ros_seeing(*publisher_counts):
    counts = list(publisher_counts)
    return SimpleNamespace(joint_states_publishers=lambda: counts.pop(0) if len(counts) > 1 else counts[0])


def test_joint_states_discovered_after_the_tui_says_running_is_accepted(running_stack):
    launch_test.check_feedback_matches(ros_seeing(0, 0, 1))


def test_joint_states_that_never_come_fail_by_name(running_stack, monkeypatch):
    monkeypatch.setattr(launch_test, "DISCOVERY_LAG_S", 0.05)
    with pytest.raises(CheckFailed, match="/joint_states"):
        launch_test.check_feedback_matches(ros_seeing(0))


def test_running_with_rosbridge_down_fails_at_once(running_stack, monkeypatch):
    monkeypatch.setattr(launch_test, "port_open", lambda port: False)
    with pytest.raises(CheckFailed, match="rosbridge is down"):
        launch_test.check_feedback_matches(ros_seeing(1))
