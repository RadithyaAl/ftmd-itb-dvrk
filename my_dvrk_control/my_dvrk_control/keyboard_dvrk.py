import rclpy
from rclpy.node import Node
from geometry_msgs.msg import PoseStamped
from sensor_msgs.msg import JointState
from pynput import keyboard # Library untuk membaca input keyboard

class KeyboardMasterNode(Node):
    def __init__(self):
        super().__init__('keyboard_master_teleop')
        
        # Publisher ke topik CRTK yang didengarkan oleh simulator PyBullet
        self.pose_pub = self.create_publisher(PoseStamped, '/dvrk/PSM1/setpoint_cp', 10)
        self.jaw_pub = self.create_publisher(JointState, '/dvrk/PSM1/jaw/setpoint_js', 10)
        
        # Inisialisasi posisi awal virtual (X, Y, Z)
        self.current_x, self.current_y, self.current_z = 0.0, 0.0, -0.1
        self.jaw_angle = 0.0
        self.step_size = 0.005 # Jarak gerak setiap kali tombol ditekan
        
        # Dengarkan keyboard di background
        self.listener = keyboard.Listener(on_press=self.on_press)
        self.listener.start()
        
        # Timer untuk publish posisi secara berkala (misal 50Hz)
        self.create_timer(0.02, self.publish_pose)

    def on_press(self, key):
        try:
            # Gerakan Translasi (Maju/Mundur, Kiri/Kanan, Atas/Bawah)
            if key.char == 'w': self.current_y += self.step_size
            elif key.char == 's': self.current_y -= self.step_size
            elif key.char == 'a': self.current_x -= self.step_size
            elif key.char == 'd': self.current_x += self.step_size
            elif key.char == 'q': self.current_z += self.step_size
            elif key.char == 'e': self.current_z -= self.step_size
            
            # Capit (Gripper)
            elif key.char == ' ':
                # Toggle capit buka/tutup
                self.jaw_angle = 0.5 if self.jaw_angle == 0.0 else 0.0
                self.publish_jaw()
                
        except AttributeError:
            pass # Abaikan tombol khusus (shift, ctrl, dll) yang belum dipetakan

    def publish_pose(self):
        # Bangun pesan PoseStamped CRTK
        msg = PoseStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.pose.position.x = self.current_x
        msg.pose.position.y = self.current_y
        msg.pose.position.z = self.current_z
        # (Tambahkan logika rotasi quaternion di sini jika tombol panah ditekan)
        
        # Kirim ke simulator
        self.pose_pub.publish(msg)

    def publish_jaw(self):
        jaw_msg = JointState()
        jaw_msg.position = [self.jaw_angle]
        self.jaw_pub.publish(jaw_msg)

def main():
    rclpy.init()
    node = KeyboardMasterNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()

if __name__ == '__main__':
    main()
