#!/usr/bin/env python
"""
Keyboard Cartesian control of a dVRK PSM using servo_cp.
You send a tool-tip pose; dVRK solves the inverse kinematics internally.
Orientation is held fixed at the start orientation (position-only control).

Keys (axes are in the arm's base frame, verify direction in RViz):
  a / d   X - / X +
  s / w   Y - / Y +
  k / i   Z - / Z +
  o / c   open / close jaw
  r       return target to start pose
  space   stop (target = current command)
  q       quit
"""

import sys
import select
import termios
import threading
import tty

import PyKDL
import crtk
import dvrk
import numpy

# --- tuning (keep conservative for first tests) ---------------------------
PERIOD = 0.01                  # 100 Hz servo loop
STEP = 0.005                   # m per key press (5 mm)
VMAX = 0.02                    # m/s max tip speed (2 cm/s)
BOX = numpy.array([0.04, 0.04, 0.04])   # allowed +/- offset from start pose (m)
START_INSERTION = 0.12         # m, tip past the cannula
JAW_OPEN = 0.5                 # rad
JAW_CLOSED = 0.0               # rad
JAW_VMAX = 1.0                 # rad/s
# --------------------------------------------------------------------------

# key -> (axis index, direction)
AXIS_KEYS = {'a': (0, -1), 'd': (0, +1),
             's': (1, -1), 'w': (1, +1),
             'k': (2, -1), 'i': (2, +1)}


class PSMKeyboardCP:
    def __init__(self, ral, arm_name='PSM1'):
        self.ral = ral
        self.arm = dvrk.psm(ral=ral, arm_name=arm_name)
        self.lock = threading.Lock()
        self.running = True
        self.start_p = None     # numpy xyz of start pose
        self.rot = None         # PyKDL.Rotation held constant
        self.target = None      # numpy xyz
        self.cmd = None         # numpy xyz
        self.jaw_target = JAW_CLOSED

    # ---------------- keyboard thread ----------------
    def keyboard_loop(self):
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)   # single keys, Ctrl-C still works
            while self.running:
                if not select.select([sys.stdin], [], [], 0.05)[0]:
                    continue
                self.handle_key(sys.stdin.read(1))
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)

    def handle_key(self, k):
        with self.lock:
            if k == 'q':
                self.running = False
            elif k in AXIS_KEYS:
                axis, sign = AXIS_KEYS[k]
                new = self.target[axis] + sign * STEP
                lo = self.start_p[axis] - BOX[axis]
                hi = self.start_p[axis] + BOX[axis]
                self.target[axis] = numpy.clip(new, lo, hi)
                print('target xyz = [{:.3f} {:.3f} {:.3f}]'.format(*self.target))
            elif k == 'o':
                self.jaw_target = JAW_OPEN
                print('jaw open')
            elif k == 'c':
                self.jaw_target = JAW_CLOSED
                print('jaw close')
            elif k == 'r':
                self.target = numpy.copy(self.start_p)
                print('target reset to start pose')
            elif k == ' ':
                self.target = numpy.copy(self.cmd)
                print('stop')

    # ---------------- main application ----------------
    def run(self):
        self.ral.check_connections()

        if not self.arm.enable(10):
            sys.exit('failed to enable within 10 seconds')
        if not self.arm.home(10):
            sys.exit('failed to home within 10 seconds')

        # joint-space move to a known safe pose (tip past cannula, tool vertical)
        jp, _ = self.arm.setpoint_jp()
        start_jp = numpy.copy(jp)
        start_jp.fill(0.0)
        start_jp[2] = START_INSERTION
        print('moving to start pose...')
        self.arm.move_jp(start_jp).wait()

        # read the resulting Cartesian pose; this is our reference
        cp, _ = self.arm.setpoint_cp()
        self.rot = PyKDL.Rotation(cp.M)
        self.start_p = numpy.array([cp.p[0], cp.p[1], cp.p[2]])
        self.target = numpy.copy(self.start_p)
        self.cmd = numpy.copy(self.start_p)
        jaw_cmd = JAW_CLOSED
        print('start tip position (m): [{:.3f} {:.3f} {:.3f}]'.format(*self.start_p))

        print(__doc__)
        kb = threading.Thread(target=self.keyboard_loop, daemon=True)
        kb.start()

        rate = self.ral.create_rate(1.0 / PERIOD)
        max_step = VMAX * PERIOD
        jaw_max_step = JAW_VMAX * PERIOD

        try:
            while self.running:
                with self.lock:
                    target = numpy.copy(self.target)
                    jaw_target = self.jaw_target

                # speed-limit the motion of the tip toward the target
                delta = target - self.cmd
                dist = numpy.linalg.norm(delta)
                if dist > max_step:
                    delta = delta * (max_step / dist)
                self.cmd = self.cmd + delta

                goal = PyKDL.Frame(self.rot,
                                   PyKDL.Vector(self.cmd[0], self.cmd[1], self.cmd[2]))
                self.arm.servo_cp(goal)

                # jaw (if this causes mode errors on your version, comment out)
                jaw_cmd += float(numpy.clip(jaw_target - jaw_cmd,
                                            -jaw_max_step, jaw_max_step))
                self.arm.jaw.servo_jp(numpy.array([jaw_cmd]))

                rate.sleep()
        except KeyboardInterrupt:
            pass
        finally:
            self.running = False
            kb.join(timeout=1.0)
            print('bye')


def main():
    argv = crtk.ral.parse_argv(sys.argv[1:])
    arm_name = argv[0] if argv else 'PSM1'
    ral = crtk.ral('psm_keyboard_cp')
    app = PSMKeyboardCP(ral, arm_name)
    ral.spin_and_execute(app.run)


if __name__ == '__main__':
    main()
