# Adding a robot URDF package to Lucy

Guide for contributors who want to add a new robot description package
(humanoid, arm, end effector, etc.) to the Lucy workspace.

Use **`so_arm101_urdf`** as the newest minimal reference, and **`inmoov_urdf`** /
**`thais_urdf`** for full humanoid examples.

Related docs:

- [developer_lucy_packages.md](developer_lucy_packages.md) - workspace / Pixi / launch
- [launcher_packages.md](launcher_packages.md) - Control Center package entries
- [pixi_setup.md](pixi_setup.md) - dependencies
- Package-level: `src/<robot>_urdf/docs/DEVELOPER.md`

---

## 1. What Lucy expects from a “robot package”

A robot package is **declarative**: description, meshes and config, no launch code. The
generic launches of `lucy_ros_packages/lucy_robot_bringup` read its manifest. A package is
selectable as `robot_package:=…` when it provides:

| Required | Purpose |
|----------|---------|
| `config/robot.yaml` | Manifest: URDF entries, `base_path`, bridge, RViz config, Gazebo spawn settings |
| `description/` | Hardware entry, Gazebo entry, shared xacro tree + meshes |
| `config/robot_definition.yaml` | Boards, actuators, sensors (no physical limits); seeds `active.yaml` in `~/.local/share/lucy` |

Nothing generated is committed: the ros2_control xacro, `controllers.yaml`, the Gazebo plugin
and bridge map, and the joint limits are generated in `~/.cache/lucy` by every launch.

Recommended extras: RViz config, `worlds/default.sdf`, Gazebo physics xacro, xacro smoke
tests, `docs/DEVELOPER.md`.

---

## 2. Package layout (canonical)

```text
my_robot_urdf/
├── package.xml
├── CMakeLists.txt
├── version.txt
├── description/
│   ├── urdf/robot.urdf.xacro            # hardware entry (real / mock)
│   ├── urdf/robot.gazebo.urdf.xacro     # Gazebo entry
│   ├── urdf/robot_common.xacro          # shared by both entries
│   ├── robot_description/
│   │   ├── urdf/properties.xacro
│   │   ├── urdf/robot_description.urdf.xacro
│   │   └── meshes/{stl|dae}/
│   └── gazebo/<name>_gazebo_physics.xacro       # hand-written
├── config/
│   ├── robot.yaml
│   ├── robot_definition.yaml
│   └── <name>_rviz.rviz
├── worlds/default.sdf
├── docs/DEVELOPER.md
└── test/test_xacro_smoke.py
```

**CMake:** install `config`, `description`, `docs`, `worlds` to `share/<package>/`.

**package.xml:** mirror `so_arm101_urdf` (`xacro`, `lucy_config_generator`). No launch
dependencies: `lucy_robot_bringup` carries them. Do **not** add an `exec_depend` on
`lucy_ros2_control` (dependency cycle).

**Manifest** `config/robot.yaml` (paths relative to the package root):

```yaml
version: 1
urdf: description/urdf/robot.urdf.xacro
gazebo_urdf: description/urdf/robot.gazebo.urdf.xacro
base_path: description
bridge: linux                    # linux | mcu_bridge
bridge_when_uncalibrated: true   # start the bridge before calibration (calibration wizard)
rviz_config: config/my_robot_rviz.rviz
gazebo:
  world: worlds/default.sdf
  entity: my_robot
  spawn_z: 0.0
  plugin_dirs: []                # extra gz plugin dirs, relative to the package install prefix
```

---

## 3. Step-by-step

### 3.1 Repository + workspace wiring

1. Create a GitHub repo (or clone the org template).
2. Add an entry under `src/` and list it in `config/repos.json` (upstream) or
   `config/repos.json.local` (local / WIP):

```json
{
  "name": "my_robot_urdf",
  "branch": "dev",
  "url_https": "https://github.com/Lucy-Robotics/my_robot_urdf.git",
  "url_ssh": "git@github.com:Lucy-Robotics/my_robot_urdf.git"
}
```

3. Run `python3 install.py` (or clone manually into `src/`).

### 3.2 Description (URDF → xacro)

1. Put the shared description in one xacro (`robot_common.xacro`): `properties.xacro`
   (scale / constants) and `robot_description.urdf.xacro` (links / joints / materials).
   It has no simulator switch.
2. Write two entries that include it:
   - **Hardware** (`robot.urdf.xacro`): includes the generated
     `$(arg ros2_control_dir)/$(arg ros2_control_file)` when `ros2_control_dir` is set.
   - **Gazebo** (`robot.gazebo.urdf.xacro`): includes `gazebo/<name>_gazebo_physics.xacro`,
     then the generated `$(arg ros2_control_dir)/gazebo.xacro` when `ros2_control_dir` is set.
     Values that differ in simulation (e.g. InMoov's heavy stand) are xacro properties the
     Gazebo entry sets before the include.
3. Resolve meshes with `file://$(arg base_path)/robot_description/meshes/...`
   (launch files pass absolute `base_path`).
4. Drop ROS 1 `<transmission>` blocks; ros2_control replaces them.
5. Keep joint names stable - they must match hardware YAML and controllers.
6. Declare the robot's capabilities with a `<lucy_capabilities>` child of
   `<robot>` in the entry xacro (ROS tools ignore unknown elements):
   ```xml
   <lucy_capabilities effort_feedback="false"/>
   ```
   - `effort_feedback`: whether the servos report effort/load. When `false`,
     the control panel hides the effort HEATMAP and ARROWS view options.
     Defaults to `true` when the element or attribute is missing.

**Bringup / pipeline note:** `lucy_bringup`, `lucy_robot_bringup` and `lucy_config_pipeline`
read `config/robot.yaml`: `urdf` for mock and real, `gazebo_urdf` for `mode:=sim`. The
generator always expands the hardware entry.

### 3.3 Robot definition

Create `config/robot_definition.yaml` (`version: 1`) with:

- `robot_name`, `generated_files` basenames
- `boards:` (topics, controller type, `board_class`, slot counts)
- `actuators:` one row per controlled URDF joint, **without** `offset`, `limit_min`,
  `limit_max`, `default`: those are the robot instance's physical limits, written into
  `active.yaml` by calibration (wizard or the panel's editor)
- `sensors:` list (may be empty; schema still requires the key)

**`servo_type`** must be `"180"`, `"270"`, or `"300"` today (PWM hobby schema).
Smart bus servos (e.g. STS3215 on SO-ARM101) still use a PWM type as a stand-in
until bus-servo support lands. Document the real hardware in `DEVELOPER.md`.

Sensor rows need `id`, `type`, `associated_actuator`, `board`, `virtual_pin`,
`physical_pin`, `min_value`, `max_value`, `enabled`. Encoder placeholders can use
`type: encoder` with `enabled: false` (see `so_arm101_urdf`).

The first launch seeds `~/.local/share/lucy/robots/<robot_package>/hardware/active.yaml` from
it. Real hardware only starts ros2_control once every enabled actuator has its limits there.

### 3.4 Generated files

Nothing to run or commit: `ensure_generated()` (called by `lucy.launch.py` and the
`control` / `gazebo` launches of `lucy_robot_bringup`) renders `active.yaml` into
`~/.cache/lucy/robots/<robot_package>/generated/` whenever it changed. Both entries must
include the generated files only when `ros2_control_dir` is set (see `so_arm101_urdf`),
so the bare description still expands for previews and tests.

To inspect the output by hand:

```bash
generate_config \
  --input ~/.local/share/lucy/robots/my_robot_urdf/hardware/active.yaml \
  --urdf src/my_robot_urdf/description/urdf/my_robot.urdf.xacro \
  --base-path src/my_robot_urdf/description \
  --output-dir /tmp/my_robot_gen \
  --targets all
```

### 3.5 Launch files

None in the robot package. `lucy_robot_bringup` provides `control`, `gazebo`,
`joint_preview`, `rviz` and `rviz_standalone`, each taking `robot_package:=my_robot_urdf`:

```bash
ros2 launch lucy_robot_bringup joint_preview.launch.py robot_package:=my_robot_urdf
ros2 launch lucy_robot_bringup control.launch.py robot_package:=my_robot_urdf use_mock_hardware:=true
ros2 launch lucy_robot_bringup gazebo.launch.py robot_package:=my_robot_urdf headless:=true
```

`control.launch.py` calls `prepare_config_dir()` + `ensure_generated()` and forwards the
manifest's entry, `base_path` and `bridge_when_uncalibrated` into `lucy_control_supervisor`.
`gazebo.launch.py` spawns the Gazebo entry with the manifest's `gazebo:` settings. Overrides
(`urdf_path`, `base_path`, `controllers_yaml`, `rviz_config`) keep their names.

### 3.6 Launcher modifier

Add a modifier (usually in `config/launcher_config.json.local` while iterating):

```json
{
  "id": "robot_my_robot",
  "name": "My Robot",
  "description": "(robot_package:=my_robot_urdf)",
  "type": "modifier",
  "dependencies": ["core"],
  "conflicts": ["robot_inmoov", "robot_thais", "robot_so_arm101", "robot_inmoov_i2"],
  "command": "robot_package:=my_robot_urdf",
  "requires_pkg": "my_robot_urdf",
  "default_on": false
}
```

Update `conflicts` on existing robot modifiers so only one robot is selected.
See [launcher_packages.md](launcher_packages.md).

### 3.7 Build and verify

```bash
colcon build --symlink-install --packages-select my_robot_urdf
source install/setup.bash

SHARE=$(ros2 pkg prefix my_robot_urdf)/share/my_robot_urdf
ros2 run xacro xacro $SHARE/description/urdf/robot.urdf.xacro base_path:=$SHARE/description
ros2 run xacro xacro $SHARE/description/urdf/robot.gazebo.urdf.xacro base_path:=$SHARE/description

ros2 launch lucy_robot_bringup joint_preview.launch.py robot_package:=my_robot_urdf
LUCY_ROBOT_PACKAGE=my_robot_urdf pixi run core
```

---

## 4. Joint-state feedback (control panel blue dots)

Lucy’s `LucySystemHardware` is **open-loop** on real PWM hardware today:
`read()` echoes the last command into `/joint_states`. Blue dots therefore track
commands unless you are in Gazebo (physics can lag) or you implement encoder
feedback.

If your robot has encoders (e.g. STS3215 magnetic encoders):

1. Document the capability and add disabled sensor placeholders.
2. Plan firmware + hardware-plugin work separately (bus read → `sensors/<board>`
   → `LucySystemHardware::read()`).

---

## 5. Reference implementations

| Package | Role | Notes |
|---------|------|-------|
| `inmoov_urdf` | Full humanoid | DAE meshes, many joints, cameras, plugins |
| `inmoov_i2_urdf` | Full humanoid (i2) | Fork of `inmoov_urdf` with the InMoov i2 model and expression joints |
| `thais_urdf` | Humanoid fork | Same contract as InMoov with renamed package |
| `so_arm101_urdf` | 6-DOF arm | STL meshes, single board/controller, encoder placeholders |

---

## 6. Checklist before opening a PR

- [ ] `package.xml` / `CMakeLists.txt` install the right directories
- [ ] `config/robot.yaml` names both entries; both expand bare and with the generated cache
- [ ] All meshes resolve (`file://` + `base_path`)
- [ ] Joint names match across URDF ↔ `robot_definition.yaml`
- [ ] `robot_definition.yaml` has no physical limits; nothing generated is committed
- [ ] `joint_preview` and mock `control` launches work
- [ ] Optional: Gazebo launch + RViz
- [ ] `docs/DEVELOPER.md` explains joints, hardware, regeneration
- [ ] Workspace `repos.json(.local)` entry + launcher modifier
- [ ] Tests (at least xacro smoke) pass in CI / colcon test
- [ ] No dependency cycle with `lucy_ros2_control`

---

## 7. PR strategy (recommended)

1. **Robot repo PR** - package contents (description, manifest, config, docs, tests).
2. **`lucy_ws` PR** - workspace docs / `repos.json` / launcher defaults when ready
   for everyone (local overrides can stay in `*.local` during development).

Use Conventional Commits (`feat:`, `docs:`, `build:`, `test:`) with one logical
change per commit when practical.

---

## 8. Troubleshooting

| Symptom | Likely cause |
|---------|--------------|
| `xacro` fails on missing include | Wrong relative path from entry xacro |
| Meshes invisible | Bad `base_path` or wrong `mesh_dir` |
| Controller won’t load | Joint name mismatch / stale `controllers.yaml` |
| Schema error on `servo_type` | Must be `180`/`270`/`300` |
| Bringup loads wrong URDF | Missing/incorrect `urdf` or `gazebo_urdf` in `config/robot.yaml` |
| Gazebo robot falls or lacks plugins | Physics xacro or `gazebo.xacro` not included by the Gazebo entry, or wrong `plugin_dirs` |
| Gazebo + real HW | One `mode:=` at a time (`mock`, `sim` or `real`) |
| Blue dots stuck on slider | Expected open-loop command echo |

---

## 9. Maintenance

Update this guide when:

- The robot-package discovery contract changes
- Hardware YAML schema gains new servo / sensor types
- Launch or config-generator patterns change
- A new reference robot lands in the workspace
