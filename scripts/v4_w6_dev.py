"""v4_w6 development runner (A4 hold/recover): SM on S1/S2 dev seeds.
Resumable: skips seeds whose result.json exists. Usage:
  PYTHONPATH=<worktree>/src python scripts/v4_w6_dev.py OUT KIND SEED_LO SEED_HI [JOBS]
KIND = normal | an S2 kind. Dev seeds only (47400-47799 per COMMON.md); formal 70000-79999 refused."""
import sys,os,json,subprocess
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
def one(a):
    out,kind,seed=a
    from dualcut.v3.scenarios import s2_overrides,train_overrides
    from dualcut.v3.skill_episode import run_skill_episode
    import contextlib,io
    d=Path(out)/kind/f'seed_{seed}'
    if (d/'result.json').exists():return json.loads((d/'result.json').read_text())
    from dualcut.v3.scenarios import S3_INSTRUCTIONS,s3_overrides
    kw={}
    if kind in S3_INSTRUCTIONS:ov=s3_overrides(kind,seed);kw=dict(instruction_id=kind,goal=S3_INSTRUCTIONS[kind])
    else:ov=train_overrides(seed) if kind=='normal' else s2_overrides(kind,seed)
    d.mkdir(parents=True,exist_ok=True)
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        r=run_skill_episode(ov,d,planner='rule',suite='dev_v4_w6',scenario_kind=kind,video=False,ts_gzip=True,**kw)
    (d/'console.txt').write_text(buf.getvalue())
    return r
if __name__=='__main__':
    out,kind,lo,hi=sys.argv[1],sys.argv[2],int(sys.argv[3]),int(sys.argv[4]);jobs=int(sys.argv[5]) if len(sys.argv)>5 else 6
    if not (lo>=40000 and hi<70000):sys.exit('dev seeds only')
    seeds=list(range(lo,hi+1))
    with ProcessPoolExecutor(jobs) as ex:
        for r in ex.map(one,[(out,kind,s) for s in seeds]):
            print(r['seed'],kind,r['success'],r['failure_reason'],'recov',r['recoveries'],'sim %.0f'%r['sim_seconds'],flush=True)
