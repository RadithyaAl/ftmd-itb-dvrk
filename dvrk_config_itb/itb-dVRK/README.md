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

## Run

**Start `dvrk_system` from inside this folder.** sawRobotIO1394 looks for the
`*-PotentiometerLookupTable.json` only in the current working directory (see
`mtsRobot1394.cpp`, `LoadPotentiometerLookupTable`), not next to the system file.
Running from anywhere else gives
`Unable to find the potentiometer lookup table file ...`.

```bash
cd ~/ros2_ws/src/ftmd-itb-dvrk/dvrk_config_itb/itb-dVRK
ros2 run dvrk_robot dvrk_system -j system-PSM2.json
```

If the log says `found 0 boards`, the PC can't reach the controller: check that the
controller is powered and the Ethernet port to it (`enp4s0` on the lab PC) is up.
