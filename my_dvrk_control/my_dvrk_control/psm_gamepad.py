#!/usr/bin/env python
"""
Gamepad control of a dVRK PSM using servo_cp (Cartesian pose, IK by dVRK).
Tested layout: Nintendo Switch Pro Controller read through evdev.

  Left stick        tip X / Y        (base frame)
  ZR / ZL           tip Z up / down  (base frame)
  Right stick       tool yaw (X) / pitch (Y)
  D-pad left/right  tool roll - / +
  East button       open jaw   (physical right button)
  South button      close jaw  (physical bottom button)
  North button      reset to start pose (physical top button)
  L bumper          DEADMAN: motion only while held (REQUIRE_DEADMAN)
  Start (+)         quit

Motion is velocity-integrated into a pose target, then sent with servo_cp.
If the controller disconnects, the script stops commanding and exits.
"""

import argparse
import math
import sys
import threading
import time

import PyKDL
import crtk
import dvrk
import numpy

import evdev
from evdev import ecodes

# --- tuning (keep conservative for first tests) ---------------------------
PERIOD = 0.01                       # 100 Hz servo loop
V_XY = 0.02                         # m/s at full stick deflection
V_Z = 0.01                          # m/s while ZR/ZL held
W_STICK = 0.8                       # rad/s at full right-stick deflection
W_ROLL = 0.8                        # rad/s while d-pad held
BOX = numpy.array([0.04, 0.04, 0.04])           # +/- from start position (m)
ANG_LIMIT = numpy.array([0.5, 0.5, 0.5])        # roll, pitch, yaw offsets (rad)
DEADZONE = 0.15                     # stick deadzone (0..1)
SMOOTH = 0.1                        # velocity low-pass (0..1, smaller = softer)
START_INSERTION = 0.12              # m, tip past the cannula
JAW_OPEN = 0.5                      # rad
JAW_CLOSED = 0.0                    # rad
JAW_VMAX = 1.0                      # rad/s
REQUIRE_DEADMAN = True              # hold L to allow motion

# flip these to +1/-1 after checking directions in RViz
SIGN_X = +1.0
SIGN_Y = -1.0       # stick up is negative on ABS_Y, so -1 makes "up" = +Y
SIGN_Z = +1.0
SIGN_PITCH = -1.0
SIGN_YAW = +1.0
SIGN_ROLL = +1.0
# --------------------------------------------------------------------------


def shape(raw):
    """Normalize raw axis (-32767..32767) with deadzone and a soft response curve."""
    v = raw / 32767.0
    if abs(v) < DEADZONE:
        return 0.0
    v = math.copysign((abs(v) - DEADZONE) / (1.0 - DEADZONE), v)
    return v * abs(v)      # quadratic: finer control near the center


def find_gamepad(path=None):
    if path:
        return evdev.InputDevice(path)
    for p in evdev.list_devices():
        try:
            dev = evdev.InputDevice(p)
        except (PermissionError, OSError):
            continue                            # keyboard, touchpad, etc.: not ours
        if dev.name == 'Pro Controller':        # not "Pro Controller (IMU)"
            return dev
    return None


class PSMGamepad:
    def __init__(self, ral, arm_name, device):
        self.ral = ral
        self.arm = dvrk.psm(ral=ral, arm_name=arm_name)
        self.dev = device
        self.lock = threading.Lock()
        self.running = True
        self.lost = False
        self.axes = {'lx': 0.0, 'ly': 0.0, 'rx': 0.0, 'ry': 0.0}
        self.hat = [0, 0]
        self.held = set()
        self.pressed = []       # button press edges, consumed by the main loop

    # ---------------- gamepad thread ----------------
    def gamepad_loop(self):
        axis_map = {ecodes.ABS_X: 'lx', ecodes.ABS_Y: 'ly',
                    ecodes.ABS_RX: 'rx', ecodes.ABS_RY: 'ry'}
        try:
            for ev in self.dev.read_loop():
                with self.lock:
                    if ev.type == ecodes.EV_ABS:
                        if ev.code in axis_map:
                            self.axes[axis_map[ev.code]] = shape(ev.value)
                        elif ev.code == ecodes.ABS_HAT0X:
                            self.hat[0] = ev.value
                        elif ev.code == ecodes.ABS_HAT0Y:
                            self.hat[1] = ev.value
                    elif ev.type == ecodes.EV_KEY:
                        if ev.value == 1:
                            self.held.add(ev.code)
                            self.pressed.append(ev.code)
                        elif ev.value == 0:
                            self.held.discard(ev.code)
                if not self.running:
                    break
        except OSError:
            self.lost = True       # controller disconnected

    # ---------------- main application ----------------
    def run(self):
        self.ral.check_connections()

        if not self.arm.enable(10):
            sys.exit('failed to enable within 10 seconds')
        if not self.arm.home(10):
            sys.exit('failed to home within 10 seconds')

        # known safe start pose with a normal move command
        jp = numpy.array([])
        t0 = time.time()
        while jp.size == 0 and time.time() - t0 < 5.0:
            jp, _ = self.arm.setpoint_jp()
            time.sleep(0.05)
        if jp.size == 0:
            sys.exit('no joint state received from the arm. Is the dVRK system '
                     'running and is the arm powered/homed? Check: '
                     'ros2 topic echo --once /PSM1/setpoint_js')
        start_jp = numpy.copy(jp)
        start_jp.fill(0.0)
        start_jp[2] = START_INSERTION
        print('moving to start pose...')
        self.arm.move_jp(start_jp).wait()

        cp, _ = self.arm.setpoint_cp()
        rot0 = PyKDL.Rotation(cp.M)
        start_p = numpy.array([cp.p[0], cp.p[1], cp.p[2]])
        pos = numpy.copy(start_p)
        ang = numpy.zeros(3)            # roll, pitch, yaw offsets
        vel = numpy.zeros(6)            # smoothed [vx, vy, vz, wroll, wpitch, wyaw]
        jaw_target = JAW_CLOSED
        jaw_cmd = JAW_CLOSED
        print('start tip position (m): [{:.3f} {:.3f} {:.3f}]'.format(*start_p))
        print(__doc__)

        th = threading.Thread(target=self.gamepad_loop, daemon=True)
        th.start()

        rate = self.ral.create_rate(1.0 / PERIOD)
        jaw_step = JAW_VMAX * PERIOD
        tick = 0

        try:
            while self.running:
                if self.lost:
                    print('\ncontroller disconnected, stopping')
                    break

                with self.lock:
                    ax = dict(self.axes)
                    hat = list(self.hat)
                    held = set(self.held)
                    pressed = self.pressed
                    self.pressed = []

                enabled = (not REQUIRE_DEADMAN) or (ecodes.BTN_TL in held)

                # button actions
                for code in pressed:
                    if code == ecodes.BTN_START:
                        self.running = False
                    elif enabled and code == ecodes.BTN_EAST:
                        jaw_target = JAW_OPEN
                    elif enabled and code == ecodes.BTN_SOUTH:
                        jaw_target = JAW_CLOSED
                    elif enabled and code == ecodes.BTN_NORTH:
                        pos = numpy.copy(start_p)
                        ang = numpy.zeros(3)
                        vel[:] = 0.0

                # desired velocity from the sticks and buttons
                z_dir = (ecodes.BTN_TR2 in held) - (ecodes.BTN_TL2 in held)
                desired = numpy.array([
                    SIGN_X * ax['lx'] * V_XY,
                    SIGN_Y * ax['ly'] * V_XY,
                    SIGN_Z * z_dir * V_Z,
                    SIGN_ROLL * hat[0] * W_ROLL,
                    SIGN_PITCH * ax['ry'] * W_STICK,
                    SIGN_YAW * ax['rx'] * W_STICK,
                ])
                if not enabled:
                    desired[:] = 0.0

                # smooth, integrate, clip to the safe workspace
                vel += SMOOTH * (desired - vel)
                pos = numpy.clip(pos + vel[:3] * PERIOD,
                                 start_p - BOX, start_p + BOX)
                ang = numpy.clip(ang + vel[3:] * PERIOD,
                                 -ANG_LIMIT, ANG_LIMIT)

                rot = rot0 * PyKDL.Rotation.RPY(ang[0], ang[1], ang[2])
                goal = PyKDL.Frame(rot, PyKDL.Vector(pos[0], pos[1], pos[2]))
                self.arm.servo_cp(goal)

                # jaw (if this causes mode errors on your version, comment out)
                jaw_cmd += float(numpy.clip(jaw_target - jaw_cmd, -jaw_step, jaw_step))
                self.arm.jaw.servo_jp(numpy.array([jaw_cmd]))

                tick += 1
                if tick % 20 == 0:      # status at 5 Hz
                    print('\r{} xyz=[{:+.3f} {:+.3f} {:+.3f}] rpy=[{:+.2f} {:+.2f} {:+.2f}] jaw={:.2f}   '
                          .format('ON ' if enabled else 'OFF', *pos, *ang, jaw_cmd),
                          end='', flush=True)

                rate.sleep()
        except KeyboardInterrupt:
            pass
        finally:
            self.running = False
            print('\nbye')


def main():
    argv = crtk.ral.parse_argv(sys.argv[1:])
    parser = argparse.ArgumentParser()
    parser.add_argument('-a', '--arm', type=str, default='PSM1',
                        choices=['PSM1', 'PSM2', 'PSM3'])
    parser.add_argument('-d', '--device', type=str, default=None,
                        help='gamepad event device, e.g. /dev/input/event15 (default: auto-detect Pro Controller)')
    args = parser.parse_args(argv)

    try:
        dev = find_gamepad(args.device)
    except PermissionError:
        sys.exit('No permission to read /dev/input. Run: sudo usermod -aG input $USER '
                 '(then log out and in again).')
    if dev is None:
        sys.exit('Pro Controller not found. Is it connected? Try -d /dev/input/eventXX')
    print('using gamepad:', dev.name, dev.path)

    ral = crtk.ral('psm_gamepad')
    app = PSMGamepad(ral, args.arm, dev)
    ral.spin_and_execute(app.run)


if __name__ == '__main__':
    main()
