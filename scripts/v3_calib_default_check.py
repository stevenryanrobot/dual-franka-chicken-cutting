"""Default-path regression check for the S3 skill-library extensions.

Runs SM (RulePlanner) on the preview development scene train_overrides(40100)
(no video) and compares timeseries.csv byte-for-byte with
evidence/v3/preview/SM_P1_normal/timeseries.csv (the behaviour the DP demos
were recorded with). Exit 0 = identical.

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_calib_default_check.py --out <scratch dir>
"""
import argparse,hashlib,json,os,sys
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
from dualcut.v3.scenarios import train_overrides
from dualcut.v3.skill_episode import run_skill_episode,git_commit

REF=Path(__file__).resolve().parents[1]/'evidence/v3/preview/SM_P1_normal/timeseries.csv'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main():
    a=argparse.ArgumentParser();a.add_argument('--out',required=True);a.add_argument('--video',action='store_true');a=a.parse_args()
    out=Path(a.out);r=run_skill_episode(train_overrides(40100),out,planner='rule',suite='check',video=a.video)
    got=sha(out/'timeseries.csv');ref=sha(REF)
    rep={'git_commit':git_commit(),'ref_sha256':ref,'run_sha256':got,'identical':got==ref,'success':r['success'],
         'skills':[e['skill'] for e in r['skills']]}
    print(json.dumps(rep,indent=1));sys.exit(0 if got==ref else 1)

if __name__=='__main__':main()
