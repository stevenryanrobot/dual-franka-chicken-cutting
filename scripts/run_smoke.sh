#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export MUJOCO_GL="${MUJOCO_GL:-egl}"
python -m dualcut.cli doctor
python -m pytest -q -m 'not render'
python -m dualcut.cli run --out runs/smoke --vision oracle
