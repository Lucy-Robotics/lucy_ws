import sys
from collections import namedtuple
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from host import disk_space  # noqa: E402
import install  # noqa: E402

GIB = disk_space.GIB
Usage = namedtuple("Usage", "total used free")
CHANNEL = "https://prefix.dev/conda-forge"

LOCK = """\
version: 6
environments:
  default:
    channels:
    - url: https://prefix.dev/conda-forge/
    packages:
      linux-64:
      - conda: https://prefix.dev/conda-forge/linux-64/vtk-base-9.6.2-py312_3.conda
      - conda: https://prefix.dev/conda-forge/linux-64/gnutls-3.8.13-h18_0.conda
      osx-arm64-macos-14-0:
      - conda: https://prefix.dev/conda-forge/osx-arm64/vtk-base-9.6.2-py312_3.conda
  docs:
    packages:
      linux-64:
      - conda: https://prefix.dev/conda-forge/noarch/sphinx-8.0-pyh_0.conda
packages:
- conda: https://prefix.dev/conda-forge/linux-64/vtk-base-9.6.2-py312_3.conda
  sha256: abc
  size: 1073741824
- conda: https://prefix.dev/conda-forge/linux-64/gnutls-3.8.13-h18_0.conda
  size: 2097152
- conda: https://prefix.dev/conda-forge/osx-arm64/vtk-base-9.6.2-py312_3.conda
  size: 536870912
- conda: https://prefix.dev/conda-forge/noarch/sphinx-8.0-pyh_0.conda
  size: 999999999
"""


def test_only_the_default_environment_of_this_platform_is_counted():
    assert disk_space.locked_downloads(LOCK, "linux-64") == {
        f"{CHANNEL}/linux-64/vtk-base-9.6.2-py312_3.conda": GIB,
        f"{CHANNEL}/linux-64/gnutls-3.8.13-h18_0.conda": 2 * 1024 ** 2}


def test_a_macos_platform_with_a_version_suffix_is_matched():
    assert disk_space.locked_downloads(LOCK, "osx-arm64") == {
        f"{CHANNEL}/osx-arm64/vtk-base-9.6.2-py312_3.conda": GIB // 2}


def test_packages_already_in_the_cache_need_no_space(tmp_path):
    (tmp_path / "vtk-base-9.6.2-py312_3").mkdir()
    expected = int(2 * 1024 ** 2 * disk_space.EXTRACTED_PER_DOWNLOADED_BYTE)
    assert disk_space.missing_package_bytes(LOCK, "linux-64", tmp_path) == expected


def fresh_workspace(tmp_path, monkeypatch):
    root = tmp_path / "lucy_ws"
    root.mkdir()
    (root / "pixi.lock").write_text(LOCK)
    monkeypatch.setattr(disk_space, "pixi_platform", lambda: "linux-64")
    return root, {"PIXI_CACHE_DIR": str(tmp_path / "cache")}


def fresh_install_bytes():
    packages = int((GIB + 2 * 1024 ** 2) * disk_space.EXTRACTED_PER_DOWNLOADED_BYTE)
    return (packages + disk_space.RUST_TOOLCHAINS_BYTES + disk_space.SOURCES_AND_BUILD_BYTES
            + disk_space.MARGIN_BYTES)


def test_a_full_disk_is_reported_before_the_install(tmp_path, monkeypatch):
    root, env = fresh_workspace(tmp_path, monkeypatch)
    shortfalls = disk_space.disk_space_shortfalls(
        root, env, usage=lambda _: Usage(0, 0, int(0.8 * GIB)), device=lambda _: 1)
    assert shortfalls == [(root, fresh_install_bytes(), int(0.8 * GIB))]


def test_the_margin_is_one_hundred_megabytes_over_the_install(tmp_path, monkeypatch):
    root, env = fresh_workspace(tmp_path, monkeypatch)
    need = fresh_install_bytes()
    enough = disk_space.disk_space_shortfalls(
        root, env, usage=lambda _: Usage(0, 0, need), device=lambda _: 1)
    short = disk_space.disk_space_shortfalls(
        root, env, usage=lambda _: Usage(0, 0, need - 1), device=lambda _: 1)
    assert disk_space.MARGIN_BYTES == 100 * 1024 ** 2
    assert enough == [] and len(short) == 1


def test_a_cache_on_another_disk_is_checked_too(tmp_path, monkeypatch):
    root, env = fresh_workspace(tmp_path, monkeypatch)
    (tmp_path / "cache" / "pkgs").mkdir(parents=True)
    shortfalls = disk_space.disk_space_shortfalls(
        root, env, usage=lambda _: Usage(0, 0, 0), device=lambda path: path.name == "pkgs")
    assert [path.name for path, _, _ in shortfalls] == ["lucy_ws", "pkgs"]


def test_a_built_workspace_needs_only_the_new_packages(tmp_path):
    for folder in ("install", ".pixi/envs/default/rustup"):
        (tmp_path / folder).mkdir(parents=True)
    needed = disk_space.space_needed(tmp_path, tmp_path / "pkgs", "", "linux-64", True)
    assert needed == {tmp_path: disk_space.MARGIN_BYTES}


def test_the_help_gives_free_and_needed_space_and_what_to_do():
    text = disk_space.disk_space_help([(Path("/home/user/lucy_ws"), 12 * GIB, 5 * GIB)])
    assert "5.0 GB free, the install needs 12.0 GB" in text
    assert "docker system prune" in text and "LUCY_SKIP_DISK_CHECK=1" in text


def test_install_stops_with_the_disk_space_help(monkeypatch, tmp_path):
    monkeypatch.delenv("LUCY_SKIP_DISK_CHECK", raising=False)
    monkeypatch.setattr(install, "disk_space_shortfalls", lambda _: [(tmp_path, 9 * GIB, GIB)])
    with pytest.raises(install.PrerequisiteError, match="the install needs 9.0 GB"):
        install.require_disk_space(tmp_path)


def test_lucy_skip_disk_check_skips_the_check(monkeypatch, tmp_path):
    monkeypatch.setenv("LUCY_SKIP_DISK_CHECK", "1")
    monkeypatch.setattr(install, "disk_space_shortfalls", lambda _: [(tmp_path, 9 * GIB, GIB)])
    install.require_disk_space(tmp_path)


def test_install_says_it_checks_the_disk(monkeypatch, tmp_path):
    monkeypatch.delenv("LUCY_SKIP_DISK_CHECK", raising=False)
    monkeypatch.setattr(install, "disk_space_shortfalls", lambda _: [])
    lines = []
    install.require_disk_space(tmp_path, lines.append)
    assert lines == [f"Checking free disk space on {tmp_path} ..."]
