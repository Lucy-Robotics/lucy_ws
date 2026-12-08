from __future__ import annotations

import os
from typing import Optional

SYSTEM_ROS_ROOT = "/opt/ros/"
SYSTEM_ROS_VARS = ("ROS_DISTRO", "ROS_VERSION", "ROS_PYTHON_VERSION", "ROS_ETC_DIR",
                   "ROS_PACKAGE_PATH")


def without_system_ros(value: str) -> str:
    return os.pathsep.join(part for part in value.split(os.pathsep)
                           if part and not part.startswith(SYSTEM_ROS_ROOT))


def drop_system_ros(env: Optional[dict] = None) -> list[str]:
    env = os.environ if env is None else env
    changed = [name for name in SYSTEM_ROS_VARS if env.pop(name, None) is not None]
    for name, value in list(env.items()):
        if SYSTEM_ROS_ROOT not in value:
            continue
        kept = without_system_ros(value)
        if kept:
            env[name] = kept
        else:
            del env[name]
        changed.append(name)
    return changed


def system_ros_notice(changed: list[str]) -> Optional[str]:
    if not changed:
        return None
    return (
        f"Ignoring the ROS sourced from {SYSTEM_ROS_ROOT} in this shell ({', '.join(changed)}): "
        "Lucy builds and runs with the ROS Pixi installs. If you run 'pixi run ...' by hand, "
        f"use a shell that does not source {SYSTEM_ROS_ROOT}*/setup.* (check ~/.bashrc, ~/.zshrc)."
    )
