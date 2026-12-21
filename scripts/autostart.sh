#!/bin/bash

if [ -z "$1" ]; then
  echo "ERROR: You forgot the IP address!"
  echo "Usage: ./autostart.sh <PI_IP>"
  exit 1
fi

IP=$1
echo "Booting Rover Autonomy on IP: $IP..."

# Kill any old sessions
tmux kill-session -t rover 2>/dev/null

# --- PANE 1: Discovery Server (Top Left) ---
tmux new-session -d -s rover
tmux send-keys -t rover "export ROS_DISCOVERY_SERVER=$IP:11811" C-m
tmux send-keys -t rover "fastdds discovery --server-id 0 -l $IP -p 11811" C-m

# --- PANE 2: Motor Bridge (Top Right) ---
tmux split-window -h
tmux send-keys -t rover "source /opt/ros/humble/setup.bash" C-m
tmux send-keys -t rover "export RMW_IMPLEMENTATION=rmw_fastrtps_cpp" C-m
tmux send-keys -t rover "export ROS_DISCOVERY_SERVER=$IP:11811" C-m
tmux send-keys -t rover "python3 serial_motor_bridge.py" C-m

# --- PANE 3: LiDAR (Bottom Left) ---
tmux select-pane -t 0
tmux split-window -v
tmux send-keys -t rover "source /opt/ros/humble/setup.bash" C-m
tmux send-keys -t rover "source ~/rover_ws/install/setup.bash" C-m
tmux send-keys -t rover "export RMW_IMPLEMENTATION=rmw_fastrtps_cpp" C-m
tmux send-keys -t rover "export ROS_DISCOVERY_SERVER=$IP:11811" C-m
tmux send-keys -t rover "ros2 launch sllidar_ros2 sllidar_a1_launch.py serial_baudrate:=115200" C-m

# --- PANE 4: TF Publisher (Bottom Middle) ---
tmux select-pane -t 1
tmux split-window -v
tmux send-keys -t rover "source /opt/ros/humble/setup.bash" C-m
tmux send-keys -t rover "export RMW_IMPLEMENTATION=rmw_fastrtps_cpp" C-m
tmux send-keys -t rover "export ROS_DISCOVERY_SERVER=$IP:11811" C-m
tmux send-keys -t rover "ros2 run tf2_ros static_transform_publisher 0 0 0.1 0 0 0 base_link laser" C-m

# --- PANE 5: Nav2 (Bottom Right) ---
tmux split-window -h
tmux send-keys -t rover "sleep 3" C-m
tmux send-keys -t rover "source /opt/ros/humble/setup.bash" C-m
tmux send-keys -t rover "export RMW_IMPLEMENTATION=rmw_fastrtps_cpp" C-m
tmux send-keys -t rover "export ROS_DISCOVERY_SERVER=$IP:11811" C-m
tmux send-keys -t rover "ros2 launch nav2_bringup bringup_launch.py use_sim_time:=False autostart:=True map:=$HOME/my_room_map.yaml" C-m

# Attach to the 5-pane view!
tmux attach-session -t rover
