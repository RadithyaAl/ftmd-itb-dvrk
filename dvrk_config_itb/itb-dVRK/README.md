# itb-dVRK

dVRK configuration of the FTMD ITB system (Si generation), copied from the lab PC
(`~/ros2_ws/src/dvrk/dvrk_config_itb`) on 2026-12-15.

| Arm | Serial | System file | Pot calibration |
|---|---|---|---|
| PSM1 | 292402 | `system-PSM1.json` | `sawRobotIO1394-PSM1-292402-PotentiometerLookupTable.json` |
| PSM2 | 846669 | `system-PSM2.json` | `sawRobotIO1394-PSM2-846669-PotentiometerLookupTable.json` |
| ECM  | 337141 | `system-ECM.json`  | `sawRobotIO1394-ECM-337141-PotentiometerLookupTable.json` |

The `*-PotentiometerLookupTable.json` files are the result of the potentiometer
calibration. **Do not regenerate or edit them by hand**; commit any new calibration
as a new commit so the old one stays in git history.

Run (the folder must be the working directory or given by path, other files are
found relative to the system file):

```bash
ros2 run dvrk_robot dvrk_system -j $(ros2 pkg prefix dvrk_config_itb)/share/itb-dVRK/system-PSM2.json
```
