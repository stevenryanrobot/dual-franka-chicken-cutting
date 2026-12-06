#!/usr/bin/env bash
# cut_w3 aggregate snapshot (TIMELINE 04:30 / 05:30 / 06:15): aggregate -> E5/E6 (zh + en).
#   bash scripts/v3_w3_snapshot.sh            # writes evidence/v3/aggregate/ (+ snapshots/<stamp>/ copy), figs/v3[/en]/E5*, E6*
# Read-only on evidence/v3/formal; safe to run while trials are still running (.tmp dirs are listed as in progress).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
STAMP=$(date +%Y%m%d_%H%M)
$PY scripts/v3_aggregate.py --expected auto
mkdir -p evidence/v3/aggregate/snapshots/$STAMP
cp evidence/v3/aggregate/*.json evidence/v3/aggregate/*.csv evidence/v3/aggregate/*.md evidence/v3/aggregate/snapshots/$STAMP/ 2>/dev/null || true
for L in zh en; do
  $PY scripts/v3_fig_e5_compare.py --lang $L 2>&1 | grep -v Warning || true
  $PY scripts/v3_fig_e6_failures.py --lang $L 2>&1 | grep -v Warning || true
done
echo "snapshot $STAMP done"
