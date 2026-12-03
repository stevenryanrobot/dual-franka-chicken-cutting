#!/bin/bash
# Sequential Isaac v2 runs (one Isaac process at a time, single GPU).
# Usage: bash v2_run_all.sh [steps...]   steps: a b c c05 d d05 rgbdvideo
cd "$(dirname "$0")"
VID=${VID:-$HOME/Documents/chicken_cutting/videos/v2/isaac_knife6_chicken_full_cut_two_views.mp4}
run() { local log=$1; shift; echo "[$(date +%T)] start $log"; ./run_isaac.sh "$@" > results/$log.log 2>&1; echo "[$(date +%T)] done $log rc=$? $(grep -o 'status= [A-Z]*' results/$log.log | tail -1)"; }
for s in "${@:-a b c c05 d d05 rgbdvideo}"; do for step in $s; do case $step in
  a)   run v2_a_rest_dt0.001 v2_stage_a_rest.py --dt 0.001; run v2_a_rest_dt0.0005 v2_stage_a_rest.py --dt 0.0005;;
  b)   run v2_b_load v2_stage_b_load.py;;
  c)   run v2_c_single_cut_dt0.001 v2_stage_c_single_cut.py --dt 0.001;;
  c05) run v2_c_single_cut_dt0.0005 v2_stage_c_single_cut.py --dt 0.0005;;
  d)   run v2_d_oracle_dt0.001_seed0 v2_stage_d_dual_arm.py --vision oracle --dt 0.001;;
  d05) run v2_d_oracle_dt0.0005_seed0 v2_stage_d_dual_arm.py --vision oracle --dt 0.0005;;
  rgbdvideo) run v2_d_rgbd_dt0.001_seed0 v2_stage_d_dual_arm.py --vision rgbd --dt 0.001 --spread --video "$VID";;
esac; done; done
