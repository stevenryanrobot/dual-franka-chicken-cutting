#!/usr/bin/env bash
# v4_w2: regenerate evidence/v4/dev/v4_w2/A2_A3_before_after.md (tables only; the narrative is in the header file)
set -eu
WT=$HOME/Documents/chicken_cutting/wt_v4_v4_w2; PY=$WT/../dual_franka_cutting/.venv/bin/python; R=$HOME/Documents/chicken_cutting/data_v4/dev/v4_w2/replay
O=$WT/evidence/v4/dev/v4_w2/A2_A3_before_after.md
{ cat $WT/evidence/v4/dev/v4_w2/A2_A3_header.md
  echo; echo "## Scripted skill sequences (dev only, not a method) — generated $(date '+%F %H:%M')"; echo
  cd $WT && PYTHONPATH=$WT/src $PY scripts/v4/w2_report.py
  echo; echo "## Round-1 AG I1 decisions replayed (no GPT; v4_w5 replay tool @37b3c4f) on dev 48100-48106, v4_w2 code"; echo
  $PY $R/v4_replay_trace_w5_37b3c4f.py --table $R
  W5=$HOME/Documents/chicken_cutting/dual_franka_cutting/evidence/v4/dev/v4_w5/replay
  if [ -d $W5 ]; then echo; echo "v3-skill baseline replays of the same I1 traces by v4_w5 (other dev seeds, 48400+; not paired):"; echo
    $PY $R/v4_replay_trace_w5_37b3c4f.py --table $W5 | grep -E '^\| (label|---)|I1_three' || true; fi
} > $O; echo wrote $O
