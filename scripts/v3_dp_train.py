"""Train a DP baseline (wrapper around dualcut.v3.dp.train; see that module
for the fixed checkpoint-selection rule).

  systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_dp_train.py \
     --mode state --demos ~/Documents/chicken_cutting/data_v3/dp/demos \
     --val ~/Documents/chicken_cutting/data_v3/dp/val_demos \
     --ckpt ~/Documents/chicken_cutting/data_v3/dp/ckpt_state --evidence evidence/v3/dp_preview/DPstate \
     --iters 30000 --batch 256
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dualcut.v3.dp.train import main
if __name__=='__main__':print(main())
