import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from host import system_ros  # noqa: E402


def sourced_jazzy_env():
    return {
        "PATH": os.pathsep.join(["/home/user/.pixi/bin", "/opt/ros/jazzy/bin", "/usr/bin"]),
        "CMAKE_PREFIX_PATH": os.pathsep.join(["/opt/ros/jazzy/opt/gz_sim_vendor", "/opt/ros/jazzy"]),
        "ROS_DISTRO": "jazzy",
        "ROS_DOMAIN_ID": "7",
        "HOME": "/home/user",
    }


def test_system_ros_paths_are_removed_and_other_paths_kept():
    env = sourced_jazzy_env()
    system_ros.drop_system_ros(env)
    assert env["PATH"] == os.pathsep.join(["/home/user/.pixi/bin", "/usr/bin"])


def test_a_variable_holding_only_system_ros_paths_is_removed():
    env = sourced_jazzy_env()
    system_ros.drop_system_ros(env)
    assert "CMAKE_PREFIX_PATH" not in env


def test_ros_distro_goes_and_the_user_domain_id_stays():
    env = sourced_jazzy_env()
    changed = system_ros.drop_system_ros(env)
    assert "ROS_DISTRO" not in env and env["ROS_DOMAIN_ID"] == "7"
    assert sorted(changed) == ["CMAKE_PREFIX_PATH", "PATH", "ROS_DISTRO"]


def test_a_clean_shell_is_left_untouched_and_gets_no_notice():
    env = {"PATH": "/usr/bin", "HOME": "/home/user"}
    assert system_ros.system_ros_notice(system_ros.drop_system_ros(env)) is None
    assert env == {"PATH": "/usr/bin", "HOME": "/home/user"}


def test_the_notice_tells_where_ros_is_sourced():
    notice = system_ros.system_ros_notice(["PATH"])
    assert "~/.bashrc" in notice and "/opt/ros/" in notice
