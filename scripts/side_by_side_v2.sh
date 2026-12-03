#!/usr/bin/env bash
# Optional MuJoCo vs Isaac side-by-side of the two independent full-cut runs
# (same task code/model/config; separate episodes, so timing differs).
set -euo pipefail
V=${1:-$HOME/Documents/chicken_cutting/videos/v2}
M=$V/mujoco_knife6_chicken_rgbd_force_full_cut_two_views.mp4
I=$V/isaac_knife6_chicken_full_cut_two_views.mp4
O=$V/mujoco_vs_isaac_knife6_chicken_side_by_side.mp4
ffmpeg -loglevel error -y -i "$M" -i "$I" -filter_complex \
"[0:v]scale=960:540,setsar=1,drawtext=text='MuJoCo 4.1':x=10:y=510:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.5[a];\
[1:v]scale=960:540,setsar=1,drawtext=text='Isaac Sim':x=10:y=510:fontsize=24:fontcolor=white:box=1:boxcolor=black@0.5[b];\
[a][b]hstack=inputs=2:shortest=0[v]" -map "[v]" -c:v libx264 -pix_fmt yuv420p -crf 21 -r 25 "$O"
echo "$O"
