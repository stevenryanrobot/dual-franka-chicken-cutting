#!/bin/bash
# Sequential Isaac v2 runs (one Isaac process at a time, single GPU).
# Usage: bash v2_run_all.sh [steps...]
#   a:<dt>  b  c:<dt>  d:<vision>:<dt>  video:<vision>:<dt>   (dt in s, e.g. 0.0005)
#   legacy aliases: a c c05 d d05 rgbdvideo
cd "$(dirname "$0")"
VID=${VID:-$HOME/Documents/chicken_cutting/videos/v2/isaac_knife6_chicken_full_cut_two_views.mp4}
run() { local log=$1; shift; echo "[$(date +%T)] start $log"; ./run_isaac.sh "$@" > results/$log.log 2>&1; echo "[$(date +%T)] done $log rc=$? $(grep -o 'status= [A-Z]*' results/$log.log | tail -1)"; }
for s in "${@:-a b c c05 d d05 rgbdvideo}"; do for step in $s; do
  case $step in a) step="a:0.001 a:0.0005";; c) step=c:0.001;; c05) step=c:0.0005;; d) step=d:oracle:0.001;; d05) step=d:oracle:0.0005;; rgbdvideo) step=video:rgbd:0.001;; esac
  for st in $step; do IFS=: read -r k x y <<< "$st"; case $k in
    a) run v2_a_rest_dt$x v2_stage_a_rest.py --dt $x;;
    b) run v2_b_load v2_stage_b_load.py;;
    c) run v2_c_single_cut_dt$x v2_stage_c_single_cut.py --dt $x;;
    d) run v2_d_${x}_dt${y}_seed0 v2_stage_d_dual_arm.py --vision $x --dt $y;;
    video) run v2_d_${x}_dt${y}_seed0 v2_stage_d_dual_arm.py --vision $x --dt $y --spread --video "$VID";;
  esac; done
done; done
