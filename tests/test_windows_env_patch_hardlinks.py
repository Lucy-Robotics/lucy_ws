"""The Windows env patches must not write through pixi's hardlinks into the package cache."""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import install  # noqa: E402

ROSBRIDGE = "import signal\n\n\ndef main(loop, handle_signal):\n" + install.ROSBRIDGE_SIGNAL_ORIGINAL
RPYUTILS = "from contextlib import contextmanager\n\n\n" + install.RPYUTILS_DLL_ORIGINAL + "    yield []\n"


def _hardlinked_from_cache(tmp_path: Path, env_relative: str, source: str) -> tuple[Path, Path]:
    cached = tmp_path / "rattler-cache" / Path(env_relative).name
    cached.parent.mkdir(parents=True)
    cached.write_text(source, encoding="utf-8")
    linked = tmp_path / "ws" / ".pixi" / "envs" / "default" / env_relative
    linked.parent.mkdir(parents=True)
    os.link(cached, linked)
    return cached, linked


def test_rosbridge_patch_leaves_the_cached_package_file_untouched(tmp_path, monkeypatch):
    monkeypatch.setattr(install.sys, "platform", "win32")
    cached, linked = _hardlinked_from_cache(
        tmp_path, "Library/lib/rosbridge_server/rosbridge_websocket", ROSBRIDGE
    )

    assert install.patch_windows_rosbridge_signals(tmp_path / "ws", log=lambda _: None) == [str(linked)]
    assert install.ROSBRIDGE_SIGNAL_PATCHED in linked.read_text(encoding="utf-8")
    assert cached.read_text(encoding="utf-8") == ROSBRIDGE


def test_rpyutils_patch_leaves_the_cached_package_file_untouched(tmp_path, monkeypatch):
    monkeypatch.setattr(install.sys, "platform", "win32")
    cached, linked = _hardlinked_from_cache(
        tmp_path, "Lib/site-packages/rpyutils/add_dll_directories.py", RPYUTILS
    )

    assert install.patch_windows_rpyutils_dll_lock(tmp_path / "ws", log=lambda _: None) == [str(linked)]
    assert install.RPYUTILS_DLL_UNLOCKED in linked.read_text(encoding="utf-8")
    assert cached.read_text(encoding="utf-8") == RPYUTILS
