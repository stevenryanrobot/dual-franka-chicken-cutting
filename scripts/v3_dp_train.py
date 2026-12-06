"""Train one DP variant (resumable; see dualcut.v3.dp.train / variants and
evidence/v3/dp/SELECTION_RULE.md).

  systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_dp_train.py --model state --variant V0
Checkpoints: ~/Documents/chicken_cutting/data_v3/dp/full/DP<model>_<variant>/ ;
curves/config/summary: evidence/v3/dp/DP<model>_<variant>/.
"""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import os;os.chdir(ROOT)
from dualcut.v3.dp.train import main
if __name__=='__main__':print(main())
