#!/usr/bin/env python3

import rclpy
from rclpy.node import Node


class DVRKController(Node):

    def __init__(self):
        super().__init__('dvrk_controller')

        self.get_logger().info('Connecting to dVRK ROS 2 system...')

        self.timer = self.create_timer(2.0, self.discover_topics)

        self.discovered = False

    def discover_topics(self):

        topics = self.get_topic_names_and_types()

        if not topics:
            self.get_logger().warning(
                'No ROS 2 topics discovered yet.'
            )
            return

        if not self.discovered:
            self.get_logger().info(
                'Successfully connected to ROS 2 graph!'
            )

            self.discovered = True

        print('\n========== dVRK INTERFACES ==========')

        for topic_name, topic_types in sorted(topics):

            if any(arm in topic_name for arm in
                   ['PSM1', 'PSM2', 'PSM3', 'ECM']):

                print(f'{topic_name} : {topic_types}')

        print('====================================\n')


def main(args=None):

    rclpy.init(args=args)

    controller = DVRKController()

    try:
        rclpy.spin(controller)

    except KeyboardInterrupt:
        pass

    finally:
        controller.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
