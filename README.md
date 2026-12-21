# ros2-autonomous-rover

An autonomous indoor rover built on **ROS 2 Humble** using a **Raspberry Pi 4**, **RPLiDAR A1**, **Nav2**, **SLAM Toolbox**, and a custom serial motor bridge with **FastDDS Discovery Server** networking.

## Demo

[![Watch the autonomous rover demo](https://img.youtube.com/vi/YOUR_VIDEO_ID/hqdefault.jpg)](https://youtu.be/UhLhInrlAwg)

## Overview

This repository holds the bringup scripts, custom odometry/TF bridge, saved occupancy-grid map, and architecture notes for a differential-drive autonomous rover:

- **Odometry & Bridge (`ros2/serial_motor_bridge.py`)**: Reads wheel/motor encoder data over serial from the Arduino motor controller, publishes odometry on `/odom`, and broadcasts the moving `odom -> base_link` transform on `/tf`.
- **Autonomous Bringup (`scripts/autostart.sh`)**: Spins up a 5-pane `tmux` session configured for `rmw_fastrtps_cpp` and a FastDDS Discovery Server (`<PI_IP>:11811`) to avoid Wi-Fi multicast buffer bottlenecks.
- **Map Assets (`maps/my_room_map.pgm`, `maps/my_room_map.yaml`)**: Saved occupancy grid generated during mapping and used for Nav2 localization/navigation.
- **Motor Controller Firmware (`firmware/arduino_motor_controller/`)**: Placeholder directory for the Arduino `.ino` sketch (currently staged from a separate Mac workstation).

## Repository Layout

```text
ros2-autonomous-rover/
├── README.md
├── LICENSE
├── .gitignore
├── ros2/
│   └── serial_motor_bridge.py          # Serial <-> /odom & TF broadcaster
├── scripts/
│   └── autostart.sh                    # 5-pane tmux + Discovery Server launcher
├── maps/
│   ├── my_room_map.pgm                 # Occupancy grid image
│   └── my_room_map.yaml                # Map resolution, origin, and thresholds
├── firmware/
│   └── arduino_motor_controller
│       └── arduino_motor_controller.ino    # Arduino .ino sketch + pinout notes
└── docs/
    ├── tf_tree.md                      # Frame hierarchy & topic notes
    └── wiring_and_bringup.md           # Serial, power, and client setup notes
```

## Localization & TF2 Architecture

ROS 2's `tf2` transform system enforces a strict **tree** (each frame has at most one parent). To separate smooth short-term motion tracking from globally corrected localization without giving `base_link` two parents, frames are chained as:

```text
map ──▶ odom ──▶ base_link ──▶ laser
```

| Frame / Edge | Source | Topic | Role |
| :--- | :--- | :--- | :--- |
| `map -> odom` | Nav2 localization (AMCL) / SLAM Toolbox | `/tf` | Corrects drift by aligning `/scan` against `/map` |
| `odom -> base_link` | `serial_motor_bridge.py` | `/tf` | Smooth short-term displacement from motor ticks |
| `base_link -> laser` | `static_transform_publisher` | `/tf_static` | Fixed `0 0 0.1 0 0 0` mounting offset for the LiDAR |

- **`/tf`**: High-rate, changing transforms.
- **`/tf_static`**: Latched/transient-local rigid mounting transforms.

## External Dependencies (Not Vendored)

Third-party drivers and ROS 2 stacks are intentionally excluded from this repository:

- **ROS 2 Humble** (`rmw_fastrtps_cpp`, `tf2_ros`, `nav2_bringup`)
- **SLAM Toolbox** (ROS 2 package used to generate `maps/my_room_map.*`)
- **Nav2** (ROS 2 navigation stack for localization, planning, and control)
- **FastDDS CLI** (`fastdds discovery` for Discovery Server routing)
- **`sllidar_ros2`** (RPLiDAR A1 driver, expected in `~/rover_ws` on the Pi):

```bash
mkdir -p ~/rover_ws/src
cd ~/rover_ws/src
git clone https://github.com/Slamtec/sllidar_ros2.git
cd ~/rover_ws
source /opt/ros/humble/setup.bash
colcon build --symlink-install
```

## Networking & Discovery Server Notes

Standard DDS multicast discovery can struggle over congested Wi-Fi links or multicast buffer limits. This setup uses a **FastDDS Discovery Server** on port `11811`:

1. Start the discovery server on the Pi (`server-id 0`, listening on `<PI_IP>:11811`).
2. Set `RMW_IMPLEMENTATION=rmw_fastrtps_cpp` and `ROS_DISCOVERY_SERVER=<PI_IP>:11811` on both the Pi and any remote visualization machine (e.g., RViz2).
3. Because DHCP can rotate the Pi's IP address across reboots, pass the active IP explicitly to `autostart.sh`.

## Usage

### 1. Copy Files to the Pi (If Staging from a Dev Machine)

```bash
scp ros2/serial_motor_bridge.py <USER>@<PI_IP>:~/
scp scripts/autostart.sh <USER>@<PI_IP>:~/
scp maps/my_room_map.* <USER>@<PI_IP>:~/
chmod +x ~/autostart.sh
```

### 2. Launch the Rover Stack

```bash
cd ~
./autostart.sh <PI_IP>
```

The script creates a `tmux` session named `rover` with five panes:

1. **Discovery Server**: `fastdds discovery --server-id 0 -l <PI_IP> -p 11811`
2. **Motor Bridge**: `python3 serial_motor_bridge.py`
3. **LiDAR**: `ros2 launch sllidar_ros2 sllidar_a1_launch.py serial_baudrate:=115200`
4. **Static TF**: `ros2 run tf2_ros static_transform_publisher 0 0 0.1 0 0 0 base_link laser`
5. **Nav2 Bringup**: `ros2 launch nav2_bringup bringup_launch.py use_sim_time:=False autostart:=True map:=$HOME/my_room_map.yaml`

## Pending Items & Hygiene

- [ ] Add the Arduino motor controller `.ino` sketch (and serial protocol / baud rate notes) to `firmware/arduino_motor_controller/`.
- [ ] Confirm `serial_motor_bridge.py` resolves its path cleanly regardless of the starting `tmux` working directory.
- [ ] Add RViz2 screenshots or a short bringup clip under `docs/` once verified end-to-end.

## License

Add your chosen license file (for example, MIT) in `LICENSE`.