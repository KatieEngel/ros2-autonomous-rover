# TF2 Transform Tree (`ros2-autonomous-rover`)

This document explains how coordinate frames are connected in **ROS 2 Humble** for this rover, why the chain is ordered the way it is, and how to verify transforms during bringup.

## Transform Chain

ROS 2's `tf2` system requires a **tree** structure—every frame can have at most one parent. To avoid conflicts between global localization and smooth local odometry, frames are chained as:

```text
map ──▶ odom ──▶ base_link ──▶ laser
```

| Parent Frame | Child Frame | Publisher / Source | Topic | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| `map` | `odom` | Nav2 (AMCL) or SLAM Toolbox | `/tf` | Corrects cumulative drift by aligning LiDAR scans (`/scan`) with the saved map (`/map`). |
| `odom` | `base_link` | `ros2/serial_motor_bridge.py` | `/tf` | Provides continuous, short-term odometry from wheel encoder ticks without sudden jumps. |
| `base_link` | `laser` | `static_transform_publisher` | `/tf_static` | Fixed rigid mounting offset (`0 0 0.1 0 0 0` in `autostart.sh`) for the RPLiDAR A1. |

## `/tf` vs. `/tf_static`

- **`/tf`**: High-frequency, time-varying transforms (`map -> odom` and `odom -> base_link`). Consumers query transforms at specific timestamps.
- **`/tf_static`**: Latched/transient-local transforms for rigid sensor mounts (`base_link -> laser`). Late-joining nodes (like RViz2) still receive the latest static transform.

## Bringup Command Reference

In `scripts/autostart.sh`, the static transform is published in Pane 4:

```bash
ros2 run tf2_ros static_transform_publisher 0 0 0.1 0 0 0 base_link laser
```

Arguments are `x y z yaw pitch roll frame_id child_frame_id` (meters and radians). Measure and update `z` (`0.1`) if the LiDAR height changes.

## Verification & Troubleshooting

With `RMW_IMPLEMENTATION=rmw_fastrtps_cpp` and `ROS_DISCOVERY_SERVER=<PI_IP>:11811` set in your shell:

1. **Inspect the full tree:**
   ```bash
   ros2 run tf2_tools view_frames
   ```
2. **Check a specific transform live:**
   ```bash
   ros2 run tf2_ros tf2_echo map laser
   ```
3. **Common failure modes:**
   - **Disconnected `map` and `odom`:** Nav2 / AMCL hasn't finished initializing or isn't receiving `/scan` or an initial pose estimate.
   - **Missing `odom -> base_link`:** `serial_motor_bridge.py` isn't running or isn't receiving valid encoder serial frames from the Arduino.
   - **Frame name mismatch:** Ensure `sllidar_ros2` publishes `/scan` with `frame_id: laser` (or update the child frame in `static_transform_publisher`).