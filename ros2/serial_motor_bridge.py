import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist, TransformStamped
from nav_msgs.msg import Odometry
from tf2_ros import TransformBroadcaster
import serial
import time
import math

def quaternion_from_euler(roll, pitch, yaw):
    qx = math.sin(roll/2) * math.cos(pitch/2) * math.cos(yaw/2) - math.cos(roll/2) * math.sin(pitch/2) * math.sin(yaw/2)
    qy = math.cos(roll/2) * math.sin(pitch/2) * math.cos(yaw/2) + math.sin(roll/2) * math.cos(pitch/2) * math.sin(yaw/2)
    qz = math.cos(roll/2) * math.cos(pitch/2) * math.sin(yaw/2) - math.sin(roll/2) * math.sin(pitch/2) * math.cos(yaw/2)
    qw = math.cos(roll/2) * math.cos(pitch/2) * math.cos(yaw/2) + math.sin(roll/2) * math.sin(pitch/2) * math.sin(yaw/2)
    return [qx, qy, qz, qw]

class SerialMotorBridge(Node):
    def __init__(self):
        super().__init__('serial_motor_bridge')

        self.serial_port = '/dev/ttyACM0'
        self.baud_rate = 115200
        self.max_pwm = 255.0
        self.speed_multiplier = 1000
        self.turn_multiplier = 100.0

        self.wheel_radius = 0.065 / 2.0
        self.wheel_separation = 0.28
        self.ticks_per_rev = 110.0
        self.meters_per_tick = (2.0 * math.pi * self.wheel_radius) / self.ticks_per_rev

        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0
        self.last_left_ticks = 0
        self.last_right_ticks = 0
        self.last_time = self.get_clock().now()
        self.first_read = True

        self.odom_pub = self.create_publisher(Odometry, 'odom', 10)
        self.tf_broadcaster = TransformBroadcaster(self)

        try:
            self.get_logger().info(f"Connecting to Arduino on {self.serial_port}...")
            self.arduino = serial.Serial(self.serial_port, self.baud_rate, timeout=0.05)
            time.sleep(2) 
            self.get_logger().info("Successfully connected to Arduino!")
        except Exception as e:
            self.get_logger().error(f"Failed to connect to Arduino: {e}")
            raise SystemExit

        self.subscription = self.create_subscription(Twist, '/cmd_vel', self.cmd_vel_callback, 10)
        self.read_timer = self.create_timer(0.05, self.read_serial_data)

        self.get_logger().info("SLAM-Ready Odometry Bridge is tracking!")

    def read_serial_data(self):
        # 1. Read any new movement data from the Arduino
        while self.arduino.in_waiting > 0:
            try:
                line = self.arduino.readline().decode('utf-8').strip()
                if line.startswith("E,"):
                    parts = line.split(',')
                    if len(parts) == 3:
                        left_ticks = int(parts[2])
                        right_ticks = int(parts[1])
                        self.calculate_odometry(left_ticks, right_ticks)
            except Exception:
                pass
        
        # 2. ALWAYS broadcast the position (Heartbeat for SLAM)
        self.publish_odometry()

    def calculate_odometry(self, left_ticks, right_ticks):
        current_time = self.get_clock().now()

        if self.first_read:
            self.last_left_ticks = left_ticks
            self.last_right_ticks = right_ticks
            self.last_time = current_time
            self.first_read = False
            return

        delta_left_ticks = left_ticks - self.last_left_ticks
        delta_right_ticks = right_ticks - self.last_right_ticks
        
        self.last_left_ticks = left_ticks
        self.last_right_ticks = right_ticks
        
        if delta_left_ticks == 0 and delta_right_ticks == 0:
            return 
        
        distance_left = delta_left_ticks * self.meters_per_tick
        distance_right = delta_right_ticks * self.meters_per_tick
        distance_center = (distance_left + distance_right) / 2.0
        delta_theta = (distance_right - distance_left) / self.wheel_separation

        self.x += distance_center * math.cos(self.theta + (delta_theta / 2.0))
        self.y += distance_center * math.sin(self.theta + (delta_theta / 2.0))
        self.theta += delta_theta
        
        self.last_time = current_time

    def publish_odometry(self):
        current_time = self.get_clock().now()
        q = quaternion_from_euler(0, 0, self.theta)

        # Broadcast as 'base_footprint' for SLAM Toolbox
        t = TransformStamped()
        t.header.stamp = current_time.to_msg()
        t.header.frame_id = 'odom'
        t.child_frame_id = 'base_footprint'
        t.transform.translation.x = self.x
        t.transform.translation.y = self.y
        t.transform.translation.z = 0.0
        t.transform.rotation.x = q[0]
        t.transform.rotation.y = q[1]
        t.transform.rotation.z = q[2]
        t.transform.rotation.w = q[3]
        self.tf_broadcaster.sendTransform(t)

        # Bridge base_footprint back to base_link for your LiDAR and RViz
        t_bridge = TransformStamped()
        t_bridge.header.stamp = current_time.to_msg()
        t_bridge.header.frame_id = 'base_footprint'
        t_bridge.child_frame_id = 'base_link'
        t_bridge.transform.rotation.w = 1.0
        self.tf_broadcaster.sendTransform(t_bridge)

        odom = Odometry()
        odom.header.stamp = current_time.to_msg()
        odom.header.frame_id = 'odom'
        odom.child_frame_id = 'base_footprint'
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.position.z = 0.0
        odom.pose.pose.orientation.x = q[0]
        odom.pose.pose.orientation.y = q[1]
        odom.pose.pose.orientation.z = q[2]
        odom.pose.pose.orientation.w = q[3]
        self.odom_pub.publish(odom)

    def cmd_vel_callback(self, msg):
        linear_x = msg.linear.x
        angular_z = msg.angular.z

        # Boost the turn multiplier so it fights friction harder
        boosted_turn = angular_z * 200.0
        left_speed = (linear_x * self.speed_multiplier) - boosted_turn
        right_speed = (linear_x * self.speed_multiplier) + boosted_turn

        left_pwm = int(max(min(left_speed, self.max_pwm), -self.max_pwm))
        right_pwm = int(max(min(right_speed, self.max_pwm), -self.max_pwm))

        # --- FRICTION BUSTER ---
        # If the brain wants to move, send at least 80 PWM
        # so the motors have the torque to actually spin the tires!
        min_power = 130

        if left_pwm > 0 and left_pwm < min_power: left_pwm = min_power
        if left_pwm < 0 and left_pwm > -min_power: left_pwm = -min_power

        if right_pwm > 0 and right_pwm < min_power: right_pwm = min_power
        if right_pwm < 0 and right_pwm > -min_power: right_pwm = -min_power
        # -----------------------

        # Swapped motors fix is maintained here
        command_str = f"{right_pwm},{left_pwm}\n"
        try:
            self.arduino.write(command_str.encode('utf-8'))
        except Exception as e:
            self.get_logger().error(f"Failed to write to serial: {e}")

    def destroy_node(self):
        if hasattr(self, 'arduino') and self.arduino.is_open:
            self.arduino.write(b"0,0\n")
            self.arduino.close()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    bridge = SerialMotorBridge()
    try:
        rclpy.spin(bridge)
    except KeyboardInterrupt:
        pass
    finally:
        bridge.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()
