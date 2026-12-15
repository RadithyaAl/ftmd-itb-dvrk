#!/usr/bin/env python
"""
Keyboard control of a dVRK PSM using servo_jp (streaming joint position).

Keys:
  1-6   select joint (1=yaw, 2=pitch, 3=insertion [m], 4=roll, 5/6=wrist)
  a / d decrease / increase selected joint target
  o / c open / close jaw
  r     return target to start pose
  space hold: target = current command (stop)
  q     quit

Design:
  - A keyboard thread only edits a TARGET (one step per key press).
  - The servo loop (100 Hz) moves the COMMAND toward the target with a
    maximum speed limit, so the arm never jumps even if you mash keys.
"""

import sys
import select
import termios
import threading
import tty

import crtk
import dvrk
import numpy

# --- tuning (keep conservative for first tests) ---------------------------
PERIOD = 0.01                                   # 100 Hz servo loop
STEP = numpy.array([0.03, 0.03, 0.005, 0.05, 0.05, 0.05])   # per key press (rad, m for joint 3)
VMAX = numpy.array([0.3, 0.3, 0.02, 0.5, 0.5, 0.5])         # max speed (rad/s, m/s for joint 3)
# soft limits: narrower than the real robot limits on purpose
LIMITS = numpy.array([[-0.6, 0.6],
                      [-0.5, 0.5],
                      [0.05, 0.20],
                      [-1.0, 1.0],
                      [-0.8, 0.8],
                      [-0.8, 0.8]])
JAW_OPEN = 0.5      # rad
JAW_CLOSED = 0.0    # rad
JAW_VMAX = 1.0      # rad/s
START_INSERTION = 0.12   # past the cannula
# --------------------------------------------------------------------------


class PSMKeyboard:
    def __init__(self, ral, arm_name='PSM1'):
        self.ral = ral
        self.arm = dvrk.psm(ral=ral, arm_name=arm_name)
        self.lock = threading.Lock()
        self.running = True
        self.selected = 0
        self.target = None
        self.start = None
        self.jaw_target = JAW_CLOSED

    # ---------------- keyboard thread ----------------
    def keyboard_loop(self):
        fd = sys.stdin.fileno()
        old = termios.tcgetattr(fd)
        try:
            tty.setcbreak(fd)   # cbreak: single keys, Ctrl-C still works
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
            elif k in '123456':
                self.selected = int(k) - 1
                print(f'selected joint {k}')
            elif k in ('a', 'd'):
                j = self.selected
                sign = 1.0 if k == 'd' else -1.0
                self.target[j] = numpy.clip(self.target[j] + sign * STEP[j],
                                            LIMITS[j, 0], LIMITS[j, 1])
                print(f'joint {j + 1} target = {self.target[j]:.3f}')
            elif k == 'o':
                self.jaw_target = JAW_OPEN
                print('jaw open')
            elif k == 'c':
                self.jaw_target = JAW_CLOSED
                print('jaw close')
            elif k == 'r':
                self.target = numpy.copy(self.start)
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

        # go to a safe start pose with a normal move command first
        jp, _ = self.arm.setpoint_jp()
        start = numpy.copy(jp)
        start.fill(0.0)
        start[2] = START_INSERTION
        print('moving to start pose...')
        self.arm.move_jp(start).wait()

        self.start = numpy.copy(start)
        self.target = numpy.copy(start)
        self.cmd = numpy.copy(start)
        jaw_cmd = JAW_CLOSED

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
                # move command toward target, speed limited
                self.cmd += numpy.clip(target - self.cmd, -max_step, max_step)
                self.arm.servo_jp(self.cmd)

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
    ral = crtk.ral('psm_keyboard')
    app = PSMKeyboard(ral, arm_name)
    ral.spin_and_execute(app.run)


if __name__ == '__main__':
    main()