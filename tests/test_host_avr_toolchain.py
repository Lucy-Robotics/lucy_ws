import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from host import avr_toolchain  # noqa: E402


def workspace_with_firmware(tmp_path):
    (tmp_path / avr_toolchain.FIRMWARE_REPO).mkdir(parents=True)
    return tmp_path


def which_only(*tools):
    return lambda name: f"/usr/bin/{name}" if name in tools else None


def avr_gcc_prints(path):
    return lambda cmd, **_: subprocess.CompletedProcess(cmd, 0, stdout=f"{path}\n")


FULL_LIBC = avr_gcc_prints("/usr/lib/avr/lib/avr6/crtatmega2560.o")
NO_LIBC = avr_gcc_prints("crtatmega2560.o")


def test_no_warning_without_the_firmware_repo(tmp_path):
    assert avr_toolchain.avr_toolchain_warning(tmp_path, which_only(), NO_LIBC, "linux") is None


def test_no_warning_with_the_whole_toolchain(tmp_path):
    root = workspace_with_firmware(tmp_path)
    which = which_only("avr-gcc", "avrdude")
    assert avr_toolchain.avr_toolchain_warning(root, which, FULL_LIBC, "linux") is None


def test_missing_tools_are_named_with_the_apt_command_on_linux(tmp_path):
    root = workspace_with_firmware(tmp_path)
    warning = avr_toolchain.avr_toolchain_warning(root, which_only(), NO_LIBC, "linux")
    assert warning.startswith("avr-gcc, avrdude not found")
    assert "sudo apt install gcc-avr avr-libc avrdude" in warning


def test_avr_gcc_without_the_mega_libc_is_reported(tmp_path):
    root = workspace_with_firmware(tmp_path)
    which = which_only("avr-gcc", "avrdude")
    warning = avr_toolchain.avr_toolchain_warning(root, which, NO_LIBC, "linux")
    assert warning.startswith("avr-libc not found")


def test_macos_gets_the_homebrew_command(tmp_path):
    root = workspace_with_firmware(tmp_path)
    warning = avr_toolchain.avr_toolchain_warning(root, which_only(), NO_LIBC, "darwin")
    assert "brew tap osx-cross/avr" in warning


def test_a_broken_avr_gcc_counts_as_missing_libc():
    def raises(cmd, **_):
        raise OSError("exec format error")
    assert avr_toolchain.has_avr_libc(raises) is False
