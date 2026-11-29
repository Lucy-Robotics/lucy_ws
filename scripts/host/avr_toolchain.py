from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from typing import Callable, Optional

FIRMWARE_REPO = Path("src") / "lucy_embedded_firmware"
AVR_TOOLS = ("avr-gcc", "avrdude")
MEGA_STARTUP_FILE = "crtatmega2560.o"


def avr_install_hint(platform: str = sys.platform) -> str:
    if platform == "darwin":
        return "brew tap osx-cross/avr && brew install osx-cross/avr/avr-gcc@9 avrdude"
    return ("sudo apt install gcc-avr avr-libc avrdude   "
            "(or: sudo dnf install avr-gcc avr-libc avrdude / sudo pacman -S avr-gcc avr-libc avrdude)")


def has_avr_libc(run: Callable = subprocess.run) -> bool:
    try:
        result = run(["avr-gcc", "-mmcu=atmega2560", f"-print-file-name={MEGA_STARTUP_FILE}"],
                     capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    found = result.stdout.strip()
    return bool(found) and found != MEGA_STARTUP_FILE


def missing_avr_parts(which: Callable = shutil.which, run: Callable = subprocess.run) -> list[str]:
    missing = [tool for tool in AVR_TOOLS if not which(tool)]
    if "avr-gcc" not in missing and not has_avr_libc(run):
        missing.append("avr-libc")
    return missing


def avr_toolchain_warning(
    project_root: Path | str,
    which: Callable = shutil.which,
    run: Callable = subprocess.run,
    platform: str = sys.platform,
) -> Optional[str]:
    if platform == "win32" or not (Path(project_root) / FIRMWARE_REPO).is_dir():
        return None
    missing = missing_avr_parts(which, run)
    if not missing:
        return None
    return (f"{', '.join(missing)} not found: the Arduino Mega firmware cannot build or flash "
            f"(the rest of Lucy works). Install it with: {avr_install_hint(platform)}")
