"""End-to-end smoke episode with knife_model='knife6' (oracle vision, rule
planner) to check the new tool in the real skill pipeline (contacts, IK).
usage: diag/tools_episode.py <tissue_model> <out_dir> [video]"""
import sys,os,json
os.environ.setdefault('MUJOCO_GL','egl')
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from dualcut.config import Config
from dualcut.run import episode
tissue=sys.argv[1];out=sys.argv[2];video=len(sys.argv)>3
cfg=Config(knife_model='knife6',tissue_model=tissue)
s=episode(cfg,out,'oracle','force','rule',video=video)
print(json.dumps({k:s[k] for k in ('success','failure','peak_force_norm_N','peak_hold_force_norm_N','forbidden_contact_events','broken_fraction','sim_seconds','wall_seconds')}))
