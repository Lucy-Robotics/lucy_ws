from __future__ import annotations

import os
import platform
import re
import shutil
import sys
from pathlib import Path
from typing import Callable, Optional

MIB = 1024 ** 2
GIB = 1024 ** 3
EXTRACTED_PER_DOWNLOADED_BYTE = 5.8
RUST_TOOLCHAINS_BYTES = 2 * GIB
SOURCES_AND_BUILD_BYTES = int(1.5 * GIB)
MARGIN_BYTES = 100 * MIB
LOCK_ENVIRONMENT = "default"
LOCK_ENTRY = re.compile(r"^\s*- (?:conda|pypi): (\S+)")
LOCK_SIZE = re.compile(r"^\s+size: (\d+)")
LOCK_ENVIRONMENT_NAME = re.compile(r"^  [\w-]+:$")
LOCK_PLATFORM_NAME = re.compile(r"^      [\w-]+:$")


def pixi_platform(system: str = sys.platform, machine: Optional[str] = None) -> str:
    arm = (machine or platform.machine()).lower() in ("arm64", "aarch64")
    if system == "darwin":
        return "osx-arm64" if arm else "osx-64"
    if system == "win32":
        return "win-64"
    return "linux-aarch64" if arm else "linux-64"


def package_cache_dir(env: Optional[dict] = None, system: str = sys.platform) -> Path:
    env = os.environ if env is None else env
    for name in ("PIXI_CACHE_DIR", "RATTLER_CACHE_DIR"):
        if env.get(name):
            return Path(env[name]) / "pkgs"
    if system == "darwin":
        base = Path.home() / "Library" / "Caches"
    elif system == "win32":
        base = Path(env.get("LOCALAPPDATA", Path.home()))
    else:
        base = Path(env.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return base / "rattler" / "cache" / "pkgs"


def package_name(url: str) -> str:
    return re.sub(r"\.(conda|tar\.bz2|whl)$", "", url.rsplit("/", 1)[-1])


def platform_matches(lock_platform: Optional[str], target: str) -> bool:
    return lock_platform == target or (lock_platform or "").startswith(f"{target}-macos-")


def locked_downloads(lock_text: str, target: str,
                     environment: str = LOCK_ENVIRONMENT) -> dict[str, int]:
    wanted, sizes = set(), {}
    section = env_name = platform_name = current = None
    for line in lock_text.splitlines():
        entry = LOCK_ENTRY.match(line)
        if section == "packages" and line.startswith("- ") and entry:
            current = entry.group(1)
        elif not line.startswith(" "):
            section = line.rstrip(":")
        elif section == "environments" and LOCK_ENVIRONMENT_NAME.match(line):
            env_name, platform_name = line.strip()[:-1], None
        elif section == "environments" and LOCK_PLATFORM_NAME.match(line):
            platform_name = line.strip()[:-1]
        elif section == "environments" and entry:
            if env_name == environment and platform_matches(platform_name, target):
                wanted.add(entry.group(1))
        elif section == "packages" and current and LOCK_SIZE.match(line):
            sizes[current] = int(LOCK_SIZE.match(line).group(1))
    return {url: sizes.get(url, 0) for url in wanted}


def missing_package_bytes(lock_text: str, target: str, cache: Path) -> int:
    downloads = locked_downloads(lock_text, target)
    missing = sum(size for url, size in downloads.items()
                  if not (cache / package_name(url)).is_dir())
    return int(missing * EXTRACTED_PER_DOWNLOADED_BYTE)


def existing_parent(path: Path) -> Path:
    while not path.exists() and path != path.parent:
        path = path.parent
    return path


def space_needed(project_root: Path, cache: Path, lock_text: str, target: str,
                 same_disk: bool) -> dict[Path, int]:
    packages = missing_package_bytes(lock_text, target, cache)
    workspace = MARGIN_BYTES
    if not (project_root / ".pixi" / "envs" / LOCK_ENVIRONMENT / "rustup").is_dir():
        workspace += RUST_TOOLCHAINS_BYTES
    if not (project_root / "install").is_dir():
        workspace += SOURCES_AND_BUILD_BYTES
    if same_disk:
        return {project_root: workspace + packages}
    return {project_root: workspace + packages, cache: packages + MARGIN_BYTES}


def disk_space_shortfalls(
    project_root: Path | str,
    env: Optional[dict] = None,
    usage: Callable = shutil.disk_usage,
    device: Callable = lambda path: os.stat(path).st_dev,
) -> list[tuple[Path, int, int]]:
    root = Path(project_root)
    lock = root / "pixi.lock"
    lock_text = lock.read_text(encoding="utf-8") if lock.is_file() else ""
    cache = package_cache_dir(env)
    root_disk, cache_disk = existing_parent(root), existing_parent(cache)
    needed = space_needed(root, cache, lock_text, pixi_platform(),
                          device(root_disk) == device(cache_disk))
    shortfalls = []
    for path, need in needed.items():
        free = usage(existing_parent(path)).free
        if free < need:
            shortfalls.append((path, need, free))
    return shortfalls


def disk_space_help(shortfalls: list[tuple[Path, int, int]]) -> str:
    lines = [f"{path}: {free / GIB:.1f} GB free, the install needs {need / GIB:.1f} GB."
             for path, need, free in shortfalls]
    lines.append("Free some space (empty the trash, 'docker system prune', unused caches in "
                 "~/.cache, old workspaces' .pixi folders), then run the install again. "
                 "LUCY_SKIP_DISK_CHECK=1 skips this check.")
    return "\n       ".join(lines)
