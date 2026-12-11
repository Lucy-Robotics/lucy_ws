# Lucy system architecture

High-level view of **`lucy_ws` and its packages** as black boxes, plus
**external actors** (control panel in the browser, MCU boards, actuators,
cameras, sim). Package internals live in each package’s `docs/architecture/`.
Index: [README.md](./README.md). Conventions for authors: [GUIDE.md](./GUIDE.md).

## System schematic

**UML Component (system context)** - Lucy workspace boundary and external actors.

```mermaid
%%{init: {"theme": "base", "themeVariables": {"darkMode": true, "background": "#0d1117", "mainBkg": "#21262d", "primaryColor": "#21262d", "primaryTextColor": "#f0f6fc", "primaryBorderColor": "#00FF41", "secondaryColor": "#161b22", "secondaryTextColor": "#f0f6fc", "secondaryBorderColor": "#00FF41", "tertiaryColor": "#161b22", "tertiaryTextColor": "#f0f6fc", "tertiaryBorderColor": "#00FF41", "lineColor": "#00FF41", "textColor": "#f0f6fc", "nodeTextColor": "#f0f6fc", "edgeLabelBackground": "#161b22", "clusterBkg": "#0d1117", "clusterBorder": "#00FF41", "titleColor": "#f0f6fc"}}}%%
flowchart TB
  subgraph externalUi ["External UI"]
    LCP["lucy_control_panel\nBrowser"]
  end

  subgraph lucyWs ["lucy_ws"]
    Pixi["Pixi_launcher"]
    ROS["lucy_ros_packages"]
    FW["lucy_embedded_firmware"]
    Robots["robot_packages"]
  end

  subgraph externalHw ["External hardware"]
    MCU["MCU"]
    Actuators["Actuators"]
    Cams["Cameras"]
  end

  subgraph externalSim ["External simulation"]
    Gazebo["Gazebo_RViz"]
  end

  LCP -->|"WebSocket rosbridge\nROS topics actions"| ROS
  Pixi -.->|"serve / launch"| LCP
  Pixi --> ROS
  Pixi --> FW
  Pixi --> Robots
  Robots -->|"URDF active.yaml"| ROS
  ROS -.->|"generate build flash"| FW
  ROS -->|"USB CDC Modbus RTU"| MCU
  FW -.->|"UF2"| MCU
  MCU --> Actuators
  Cams -->|"image topics"| ROS
  ROS -->|"image topics"| LCP
  ROS -->|"joint_states TF"| Gazebo
  Gazebo -->|"gz_ros2_control"| Robots

  linkStyle default stroke:#00FF41,stroke-width:2px
```

| Node | Meaning |
|------|---------|
| `lucy_control_panel` | External UI - React app in the browser (rosbridge client) |
| `Pixi_launcher` | Pixi env, `repos.json`, Control Center / launch |
| `lucy_ros_packages` | Bringup, generic robot launches (`lucy_robot_bringup`), ros2_control, config pipeline, Modbus bridge, cameras, msgs |
| `robot_packages` | Declarative `*_urdf` packages (e.g. `inmoov_urdf`, `so_arm101_urdf`): description, `config/robot.yaml` manifest, no launch code |
| `MCU` | Microcontrollers |
| `Actuators` | PWM and/or UART bus motors (and related I2C/ADC devices when configured) |
| `Gazebo_RViz` | Sim / viz; no Modbus |

## How the pieces connect (real robot)

| From | To | Path |
|------|-----|------|
| `lucy_control_panel` (browser) | `lucy_ros_packages` | rosbridge WebSocket: trajectories, config services/actions, camera subscribe |
| Robot packages (`*_urdf`) | `lucy_ros_packages` | Manifest + hardware/Gazebo URDF entries + robot definition (radians, no physical limits); the calibrated `active.yaml` lives in `~/.local/share/lucy` |
| Config pipeline | `lucy_embedded_firmware` | Per-board YAML → Cargo build → UF2 flash |
| ros2_control | MCU | `LucySystemHardware` → SHM → `lucy_modbus_bridge` → USB Modbus |
| MCU | Actuators | PWM and/or UART bus (plus I2C/ADC when configured) |
| Cameras | Control panel | ROS image topics through bringup → rosbridge |
| Gazebo | Robot | `gz_ros2_control` - **no** SHM/Modbus |

## Units (cross-cutting)

| Layer | Unit |
|-------|------|
| Robot hardware YAML | radians |
| Control panel editors | degrees (UI only) |
| SHM + Modbus registers | milliradians |

## Multi-robot

Launcher `robot_package` selects which robot package’s URDF and
hardware config the stack uses. `lucy_robot_bringup` reads that package's `config/robot.yaml`:
the hardware entry (`urdf`) for `mock` and `real`, the Gazebo entry (`gazebo_urdf`) for `sim`. Workspace `config/repos.json` only
pins git remotes/branches.

## Where the robot config lives

Robot packages hold the robot **definition** only (`config/robot_definition.yaml`: wiring,
servo types, no physical limits). Each robot's state and derived files live outside them:

```
${LUCY_DATA_DIR:-${XDG_DATA_HOME:-~/.local/share}/lucy}/robots/<robot_package>/
  hardware/    active.yaml (single source of truth), configs/, backups/, ...
${LUCY_CACHE_DIR:-${XDG_CACHE_HOME:-~/.cache}/lucy}/robots/<robot_package>/
  generated/   <robot>_ros2_control.xacro, controllers.yaml, joint_limits.yaml, gazebo files
  firmware/    per-board firmware config
```

The first start seeds `active.yaml` from the definition. Every launch regenerates the cache
when `active.yaml` changed, so `rm -r ~/.cache/lucy` is always safe. A real robot whose
enabled actuators lack physical limits starts without ros2_control ("calibration requise")
until it is calibrated. Details and overrides (`LUCY_CONFIG_DIR`):
[lucy_config_pipeline README](../../src/lucy_ros_packages/lucy_config_pipeline/README.md#where-the-config-lives).

## Related

- [Architecture index](./docs/architecture/README.md)
- [Architecture guide](./GUIDE.md)
- [ros2_control notes](../../src/lucy_ros_packages/docs/ROS2_CONTROL.md)
- [Pipeline / SHM](../../src/lucy_ros_packages/docs/architecture/pipeline_shm.md)
- [Firmware](../../src/lucy_embedded_firmware/docs/architecture/firmware.md)
