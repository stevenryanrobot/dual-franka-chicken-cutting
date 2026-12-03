#!/bin/bash
# Stage 7: same config set on MuJoCo (project venv) and Isaac (this backend).
# One Isaac process at a time.  Usage: bash isaac/stage7_run.sh
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"; ROOT="$HERE/.."; OUT="$HERE/results/stage7"; mkdir -p "$OUT"
cd "$HERE"
for c in default half_step noisy stiffer; do
  [ -f "$OUT/mujoco_$c/summary.json" ] || systemd-run --user --scope -q -p MemoryMax=8G "$ROOT/.venv/bin/dualcut" run --config "$ROOT/configs/$c.json" --vision oracle --out "$OUT/mujoco_$c" > "$OUT/mujoco_$c.log" 2>&1
  [ -f "$HERE/results/stage5_stage7_isaac_$c.json" ] || ./run_isaac.sh stage5_dual_arm.py --vision oracle --config "$ROOT/configs/$c.json" --tag "stage7_isaac_$c" > "$HERE/results/stage5_stage7_isaac_$c.log" 2>&1
done
# RGB-D vision (vision_probe verification) on both engines, default config
[ -f "$OUT/mujoco_default_rgbd/summary.json" ] || MUJOCO_GL=egl systemd-run --user --scope -q -p MemoryMax=8G "$ROOT/.venv/bin/dualcut" run --config "$ROOT/configs/default.json" --vision rgbd --out "$OUT/mujoco_default_rgbd" > "$OUT/mujoco_default_rgbd.log" 2>&1
[ -f "$HERE/results/stage5_stage7_isaac_default_rgbd.json" ] || ./run_isaac.sh stage5_dual_arm.py --vision rgbd --config "$ROOT/configs/default.json" --tag "stage7_isaac_default_rgbd" > "$HERE/results/stage5_stage7_isaac_default_rgbd.log" 2>&1
"$ROOT/.venv/bin/python" "$HERE/stage7_compare.py"
