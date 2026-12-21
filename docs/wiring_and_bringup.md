# Wiring and Bringup Guide

This guide covers the physical connections, external ROS 2 dependencies, networking configuration, and launch steps for bringing up `ros2-autonomous-rover` on **ROS 2 Humble**.

## Hardware Overview

- **Compute**: Raspberry Pi 4 (headless, accessed over SSH)
- **LiDAR**: Slamtec RPLiDAR A1 (`115200` baud, driven by external `sllidar_ros2`)
- **Motor Controller**: Arduino microcontroller (firmware `.ino` sketch staged from a separate Mac workstation into `firmware/arduino_motor_controller/`)
- **Odometry & Bridge**: `ros2/serial_motor_bridge.py`

## Connections & Power Hygiene

- **Raspberry Pi ↔ Arduino**: Connect via USB serial cable. Verify the device path on the Pi before launching (for example, `/dev/ttyUSB0` or `/dev/ttyACM0`, ideally using a persistent `/dev/serial/by-id/` symlink if multiple USB devices are attached).
- **Raspberry Pi ↔ RPLiDAR A1**: Connect via USB-to-UART adapter/interface as required by `sllidar_ros2`.
- **Motor Power Separation**: Keep motor/driver power isolated from the Raspberry Pi 5 V logic rail where possible, share a common ground between the motor controller and logic reference, and verify battery voltage before enabling drive commands.

## External Dependencies (Not Vendored)

Install and build these outside the repository on the Raspberry Pi:

- **ROS 2 Humble** (`rmw_fastrtps_cpp`, `tf2_ros`, `nav2_bringup`, `slam_toolbox`)
- **FastDDS CLI** (`fastdds discovery`)
- **`sllidar_ros2`** in `~/rover_ws`:

```bash
mkdir -p ~/rover_ws/src
cd ~/rover_ws/src
git clone https://github.com/Slamtec/sllidar_ros2.git
cd ~/rover_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
```

## Staging Files from Your Dev Machine

From your Windows/dev machine repo root:

```powershell
scp .\ros2\serial_motor_bridge.py <USER>@<PI_IP>:~/
scp .\scripts\autostart.sh <USER>@<PI_IP>:~/
scp .\maps\my_room_map.pgm .\maps\my_room_map.yaml <USER>@<PI_IP>:~/
```

On the Pi:

```bash
chmod +x ~/autostart.sh
```

## Networking: FastDDS Discovery Server

Because DHCP leases can change across reboots and Wi-Fi multicast can hit buffer limits:

1. Find the Pi's current IP address (`hostname -I` or router reservation).
2. Run `autostart.sh` with that IP so Pane 1 starts `fastdds discovery --server-id 0 -l <PI_IP> -p 11811`.
3. On any remote workstation (for example, running RViz2), match the transport and discovery server:

```bash
export RMW_IMPLEMENTATION=rmw_fastrtps_cpp
export ROS_DISCOVERY_SERVER=<PI_IP>:11811
```

## Bringup Procedure

1. SSH into the Pi (`ssh <USER>@<PI_IP>`).
2. Start the 5-pane `tmux` session:

```bash
cd ~
./autostart.sh <PI_IP>
```

3. Confirm the panes are healthy:
   - **Pane 0**: Discovery Server listening on `<PI_IP>:11811`
   - **Pane 1**: `serial_motor_bridge.py` (run from `~` where the script lives, or update `autostart.sh` to `cd` to its folder)
   - **Pane 2**: `sllidar_a1_launch.py` publishing `/scan`
   - **Pane 3**: `static_transform_publisher` broadcasting `base_link -> laser`
   - **Pane 4**: `nav2_bringup bringup_launch.py` with `map:=$HOME/my_room_map.yaml`

## Quick Troubleshooting

- **Serial bridge exits immediately**: Check USB permissions (`dialout` group), confirm the serial port/baud rate matches the Arduino sketch, and verify `serial_motor_bridge.py` is in the starting directory of its `tmux` pane.
- **No `/scan` or Nav2 waits on transforms**: Check `docs/tf_tree.md` to confirm `map -> odom -> base_link -> laser` is intact.
- **Remote RViz2 sees no topics**: Verify both machines share the exact same `<PI_IP>:11811` in `ROS_DISCOVERY_SERVER` and `RMW_IMPLEMENTATION=rmw_fastrtps_cpp`.