#!/bin/bash
# Run an Isaac Sim 5.1.0 standalone script headless, memory-capped.
# This local ~/isaacsim install has torch/psutil/typing_extensions removed from
# its pip archives (moved to the Isaac Lab conda env); a private symlink overlay
# provides the same torch-2.7.0+cu128 without modifying the shared install.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OVERLAY="${CUT_W1_PYDEPS:-$HOME/Documents/chicken_cutting/workers/cut_w1_pydeps}"
export PYTHONPATH="$OVERLAY:$HERE/../src${PYTHONPATH:+:$PYTHONPATH}"
export OMNI_KIT_ACCEPT_EULA=YES
unset CONDA_PREFIX CONDA_DEFAULT_ENV CONDA_SHLVL
exec systemd-run --user --scope -q -p MemoryMax=30G "$HOME/isaacsim/python.sh" "$@"
