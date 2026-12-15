import crtk
import dvrk
import numpy
import sys
import math


class PSMTest:
    def __init__(self, ral, arm_name='PSM1'):
        self.ral = ral
        self.arm = dvrk.psm(ral=ral, arm_name=arm_name)

    def run(self):
        self.ral.check_connections()

        if not self.arm.enable(10):
            sys.exit('failed to enable within 10 seconds')
        if not self.arm.home(10):
            sys.exit('failed to home within 10 seconds')

        jp, _ = self.arm.setpoint_jp()
        print('Current jp:', jp)

        # move to a safe start pose (insertion past the cannula)
        goal = numpy.copy(jp)
        goal.fill(0)
        goal[2] = 0.12
        self.arm.move_jp(goal).wait()

        # small joint 0 motion (radians)
        goal[0] += 0.05
        self.arm.move_jp(goal).wait()

        # jaw
        self.arm.jaw.open().wait()
        self.arm.jaw.close().wait()

def run_servo(self):
        period = 0.01  # 100 Hz
        rate = self.ral.create_rate(1.0 / period)
        jp, _ = self.arm.setpoint_jp()
        start = numpy.copy(jp)
        for i in range(500):  # 5 seconds
            goal = numpy.copy(start)
            goal[0] = start[0] + 0.1 * math.sin(2 * math.pi * i / 250)
            self.arm.servo_jp(goal)
            rate.sleep()


def main():
    crtk.ral.parse_argv(sys.argv[1:])
    ral = crtk.ral('psm_test')
    app = PSMTest(ral)
    ral.spin_and_execute(app.run)


if __name__ == '__main__':
    main()