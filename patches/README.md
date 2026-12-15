# Local changes to upstream repos

These repos come from `dvrk.repos` (pinned commits). Our modifications are kept here
as patches instead of forks.

| Patch | Repo | What it changes |
|---|---|---|
| `dvrk_pybullet.patch` | `src/dvrk_pybullet` | imports `RobotConfig` etc. from `dvrk_arm_description.config` instead of `dvrk_simulator_base.config`; `open_xr.launch.py` simplified: PyBullet GUI forced on, keyboard system config, no console overlay |
| `sawOpenXR.patch` | `src/sawOpenXR` | `openxr_pybullet.launch.py` rewritten to launch the PyBullet patient cart + OpenXR console directly |

`dvrk_pybullet_files/system-Keyboard-patient-cart-ROS.json` is needed by the patched
`open_xr.launch.py`. On the lab PC it had only been put in `install/`, so a clean
rebuild would have lost it; the apply step below puts it in the source tree.

## Apply (after `vcs import`)

```bash
cd ~/ros2_ws/src
git -C dvrk_pybullet apply ../ftmd-itb-dvrk/patches/dvrk_pybullet.patch
git -C sawOpenXR     apply ../ftmd-itb-dvrk/patches/sawOpenXR.patch
cp ftmd-itb-dvrk/patches/dvrk_pybullet_files/system-Keyboard-patient-cart-ROS.json dvrk_pybullet/share/open-xr/
```

## Update a patch after changing the upstream repo

```bash
cd ~/ros2_ws/src
git -C dvrk_pybullet diff > ftmd-itb-dvrk/patches/dvrk_pybullet.patch
git -C sawOpenXR     diff > ftmd-itb-dvrk/patches/sawOpenXR.patch
```
