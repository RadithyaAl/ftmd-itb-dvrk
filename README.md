# ftmd-itb-dvrk

Repository of the dVRK at FTMD, Bandung Institute of Technology (ITB).

## Contents

| Path | What it is |
|---|---|
| `my_dvrk_control/` | ROS 2 Python package: PSM teleoperation with keyboard and gamepad (`servo_jp` / `servo_cp`), `keyboard_dvrk` (keyboard teleop for the PyBullet sim), `dvrk_controller` (lists dVRK topics) |
| `dvrk_config_itb/` | ITB system configs (PSM1, PSM2, ECM) and potentiometer calibration results |
| `patches/` | Our changes to upstream `dvrk_pybullet` and `sawOpenXR` (see `patches/README.md`) |
| `dvrk.repos` | Upstream dVRK stack (cisst-saw, crtk, dvrk), pinned to the exact commits we use |

The upstream dVRK code is **not** stored here. It is pulled in from the `dvrk.repos` file.

## Environment

ROS 2 **Jazzy** on Ubuntu 24.04. On our machines ROS runs inside a distrobox container,
so every build/run command must be done inside it:

```bash
distrobox enter dvrk-env
source /opt/ros/jazzy/setup.bash
```

## Set up a workspace from scratch

```bash
# inside the dvrk-env distrobox
sudo apt install python3-vcstool python3-colcon-common-extensions
mkdir -p ~/ros2_ws/src && cd ~/ros2_ws/src
git clone git@github.com:RadithyaAl/ftmd-itb-dvrk.git
vcs import --input ftmd-itb-dvrk/dvrk.repos
# apply our upstream changes, see patches/README.md
cd ~/ros2_ws
colcon build --symlink-install --cmake-args -DCMAKE_BUILD_TYPE=Release
source install/setup.bash
```

Follow the official dVRK docs for system dependencies (https://dvrk.readthedocs.io).

## Running

```bash
# inside the dvrk-env distrobox, after: source ~/ros2_ws/install/setup.bash
# dVRK console with the ITB config
# must run FROM the config folder: the pot lookup table is only searched in the working directory
cd ~/ros2_ws/src/ftmd-itb-dvrk/dvrk_config_itb/itb-dVRK
ros2 run dvrk_robot dvrk_system -j system-PSM2.json

# PSM control
# arm defaults to PSM1; pass the arm you're using
ros2 run my_dvrk_control psm_gamepad --arm PSM2
ros2 run my_dvrk_control psm_keyboard PSM2
ros2 run my_dvrk_control psm_keyboard_cp PSM2

# simulator / tools
ros2 run my_dvrk_control keyboard_dvrk     # needs python3-pynput
ros2 run my_dvrk_control dvrk_controller
```

## Updating the pinned upstream versions

```bash
cd ~/ros2_ws/src
vcs export --exact cisst-saw crtk dvrk > ftmd-itb-dvrk/dvrk.repos
```
