# Lucy ROS 2 workspace (Jazzy)

[![CI: dev](https://github.com/Lucy-Robotics/lucy_ws/actions/workflows/install-and-launch.yml/badge.svg?branch=dev)](https://github.com/Lucy-Robotics/lucy_ws/actions/workflows/install-and-launch.yml?query=branch%3Adev)
[![CI: master](https://github.com/Lucy-Robotics/lucy_ws/actions/workflows/install-and-launch.yml/badge.svg?branch=master)](https://github.com/Lucy-Robotics/lucy_ws/actions/workflows/install-and-launch.yml?query=branch%3Amaster)
[![codecov](https://codecov.io/gh/Lucy-Robotics/lucy_ws/branch/master/graph/badge.svg)](https://codecov.io/gh/Lucy-Robotics/lucy_ws)
[![release](https://img.shields.io/github/v/release/Lucy-Robotics/lucy_ws)](https://github.com/Lucy-Robotics/lucy_ws/releases)
[![license](https://img.shields.io/github/license/Lucy-Robotics/lucy_ws)](LICENSE)
[![Discord](https://img.shields.io/discord/1272611839775084564?label=Discord&logo=discord&logoColor=white&color=5865F2)](https://discord.com/invite/g4KNZ3eeBd)

Workspace bringup for the Lucy / InMoov humanoid. ROS 2 Jazzy, Gazebo, RViz, and the web control panel run **natively** via [Pixi](https://pixi.prefix.dev/) and [RoboStack](https://robostack.github.io/).

## Requirements

| Requirement | Linux | macOS | Windows |
|-------------|-------|-------|---------|
| [Git](https://git-scm.com/downloads) | ✓ | ✓ | ✓ ([Git for Windows](https://git-scm.com/install/windows)) |
| [Python 3](https://www.python.org/downloads/) (for `Lucy.py`) | ✓ | ✓ | ✓ |
| [Pixi](https://pixi.prefix.dev/latest/installation/) **≥ 0.78** (installed by `install.py` if missing) | ✓ | ✓ | ✓ |
| **tmux** (multi-window launcher; installed by `install.py` with `pixi global install tmux` if missing) | ✓ | ✓ | - (launcher runs directly) |

ROS packages are installed by Pixi into `.pixi/`.

GUI apps (RViz, Gazebo, rqt) are native. Platform-specific notes (Wayland, AirPlay port conflicts) are in the [developer guide](docs/developer_lucy_packages.md#platform-setup).

## Get the repository

**Clone (recommended):**

```bash
git clone https://github.com/Lucy-Robotics/lucy_ws.git
cd lucy_ws
```

**Or** download the ZIP from GitHub (**Code → Download ZIP**), extract, and `cd lucy_ws`.

## Quickstart

### Linux / macOS

```bash
python3 Lucy.py
```

**Update** opens a screen listing each component and repo. The checkbox colour gives its state: green is installed, yellow has something to apply, red failed, grey is not installed. On a repo row, the bottom line shows its version and last update, Right enters its branch list and Up/Down picks a branch (for `lucy_ws`, Update checks it out first and restarts Lucy). The screen opens on `config/repos.json.local` and writes each branch and component choice to it straight away: `branch` and `enabled` on each repo. Update applies the file, so a choice made before Exit is still there, in yellow, next time. Simulation and Visualisation have no repo, so they stay in `.env` and are saved by Update. Pressing the Update button shows the steps next to the live logs in tmux, side by side or stacked to fit the window. Drag in the logs to copy them; the full log is saved to `log/update.log`.

If you choose to install pixi beforehand, you will need to source it:
```
export PATH="$HOME/.pixi/bin:$PATH"
```

<details>
<summary>NixOS</summary>

Run `pixi run firmware-setup` or `pixi run setup-udev` — on NixOS it prints a **host-specific** snippet (absolute path to `config/udev/99-lucy-usb-serial.rules` + your username) to paste into `configuration.nix` / a flake module, then:

```bash
sudo nixos-rebuild switch
```

Re-login and unplug/replug USB boards. Until then, hold BOOTSEL while plugging for a one-shot UF2 flash.

Also enable [nix-ld](https://github.com/nix-community/nix-ld) (`programs.nix-ld.enable = true;` — included in the printed snippet). Gazebo/RViz: nixGL (e.g. `nixGLIntel`) on `PATH`, or `/run/opengl-driver/lib`. Do not set `LUCY_NIX_GL=0`. See `.env.example` / `scripts/nix_gl_env.sh` for optional GL overrides.

</details>

### Windows

`Lucy-Setup.exe` is built from [Lucy-Windows-Installer](https://github.com/Lucy-Robotics/Lucy-Windows-Installer).

Keep the workspace in a path **without spaces**. Pixi console scripts (colcon, pytest, ROS 2 nodes) embed the interpreter path unquoted and cannot start from one.
Pixi resolves **`win-64`** on Windows-on-ARM too. `pixi.lock` has no `win-arm64`.

**Note:** The Lucy launcher is not available on Windows. Instead, use the following commands to start the components with Pixi, one per terminal:

```powershell
pixi run core            # robot stack, rosbridge on port 9090
pixi run control-panel   # http://localhost:4004
pixi run rviz            # optional viewer
```

Windows is **visualisation only** for now. `pixi run core` starts a `/joint_states` stand-in so the panel renders and follows the sliders, but nothing reaches hardware, and `pixi run sim*` refuses to start: ros2_control crashes on Windows ([pal_statistics#27](https://github.com/pal-robotics/pal_statistics/issues/27)), and Gazebo runs a `controller_manager` in-process through `gz_ros2_control`, so it goes down with it. See the [developer guide](docs/developer_lucy_packages.md).

## Using the Lucy launcher

**Launch** starts a **tmux** session (Linux/macOS) and the **Lucy Launch Screen** TUI (`python -m launcher`, or `python launcher.py` / `./launch_lucy.sh`):

| Key | Action |
|-----|--------|
| **Up/Down** | Navigate |
| **Space** | Toggle a package or tool |
| **Enter** | Apply changes / Start / Restart |
| **X** | Stop all processes and exit |

**Components you can enable:**

- **Core** - base robot stack (`lucy_bringup`)
- **Mode** (one, under Core) - Simulator (mock hardware, default), Physics Simulator (Gazebo, optional **Headless**), Hardware (the robot package picks its bridge)
- **Control Interfaces** - Control Panel (web UI), Lucy CLI
- **Tools** - Visualizer (RViz), Console, rqt

> **Recommended starting point:** **Core + Control Panel**  (the web 3D viewer is enough for most work without heavy GUI apps)

**tmux windows** (Linux/macOS):

- **`Ctrl+B` then `W`** - window list
- **`Ctrl+B` then `N`** / **`P`** - next / previous window

On Windows, the Control Center runs without tmux (one process tree). Gazebo, RViz, and rqt still open as native GUI apps when enabled.

## How to use your own robot?

Lucy selects the robot package with `robot_package:=…` or `LUCY_ROBOT_PACKAGE`.

| Robot | Package | First-time / real hardware |
|-------|---------|----------------------------|
| SO-ARM101 | `so_arm101_urdf` | **[Hardware setup](src/so_arm101_urdf/docs/HARDWARE_SETUP.md)** - LeRobot calibrate, apply limits, regenerate, then `pixi run real` |
| InMoov | `inmoov_urdf` | Package docs under `src/inmoov_urdf/` |
| InMoov i2 | `inmoov_i2_urdf` | Package docs under `src/inmoov_i2_urdf/` |
| Thais | `thais_urdf` | Package docs under `src/thais_urdf/` |
| Marty v2 | `marty_urdf` | Mock and Gazebo - [developer guide](src/marty_urdf/docs/DEVELOPER.md) |
| Reachy Humanoid | `reachy_mini_so101_humanoid_urdf` | Mock and Gazebo - [developer guide](src/reachy_mini_so101_humanoid_urdf/docs/DEVELOPER.md) |
| Unitree G1 | `unitree_g1_urdf` | Mock and Gazebo - [developer guide](src/unitree_g1_urdf/docs/DEVELOPER.md) |
| Unitree R1 | `unitree_r1_urdf` | Mock and Gazebo - [developer guide](src/unitree_r1_urdf/docs/DEVELOPER.md) |

Example (SO-ARM101 after calibration):

```bash
LUCY_ROBOT_PACKAGE=so_arm101_urdf pixi run real
```

Adding a new robot package: [docs/adding_robot_packages.md](docs/adding_robot_packages.md) (when present).

## Developer setup

For developer mode, see the **[developer guide](docs/developer_lucy_packages.md)**.

## Architecture

- **[Architecture index](docs/architecture/README.md)** - schematics and guide
- **[System overview](docs/architecture/overview.md)** - workspace packages, browser, MCU, peripherals

## Contributing

Contributions are very welcome: bug reports, feature ideas, documentation, and code.

Read **[CONTRIBUTING.md](CONTRIBUTING.md)**, and the **[Code of Conduct](CODE_OF_CONDUCT.md)**.

## License

This project is licensed under the **GNU General Public License v3.0**. See [LICENSE](LICENSE) for the full text.

[Lucy](https://lucy-robotics.com) builds on the [InMoov](https://inmoov.fr/) open-source humanoid project and the [SO101](https://huggingface.co/docs/lerobot/en/so101).
