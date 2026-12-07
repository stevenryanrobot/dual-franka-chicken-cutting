"""v4_w6: run a queue of (variant, kind, seed) dev episodes, JOBS at a time, one subprocess per episode.
variant 'base' = master code (dual_franka_cutting/src); anything else = this worktree's src with W6_VARIANT=<variant>.
Resumable (an episode with result.json is skipped). Usage: python v4_w6_queue.py OUTROOT JOBS spec [spec...]
spec = variant:kind:lo-hi   (dev seeds only)"""
import sys,os,subprocess,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
H=Path.home()/'Documents/chicken_cutting';W=H/'wt_v4_v4_w6';PY=str(H/'dual_franka_cutting/.venv/bin/python')
out=Path(sys.argv[1]);jobs=int(sys.argv[2]);tasks=[]
for sp in sys.argv[3:]:
    v,k,r=sp.split(':');lo,hi=map(int,r.split('-'))
    assert 40000<=lo<=hi<70000,'dev seeds only'
    tasks+=[(v,k,s) for s in range(lo,hi+1)]
def run(t):
    v,k,s=t;d=out/v/k/f'seed_{s}'
    if not (d/'result.json').exists():
        env=dict(os.environ,MUJOCO_GL='egl',PYTHONPATH=str(H/'dual_franka_cutting/src' if v=='base' else W/'src'))
        env.pop('W6_VARIANT',None)
        if v!='base':env['W6_VARIANT']=v
        subprocess.run([PY,str(W/'scripts/v4_w6_dev.py'),str(out/v),k,str(s),str(s),'1'],env=env,cwd=str(H/'dual_franka_cutting'),capture_output=True)
    try:r=json.loads((d/'result.json').read_text());return f"{v} {k} {s} {r['success']} {r['failure_reason']} recov={r['recoveries']} sim={r['sim_seconds']:.0f}"
    except Exception as e:return f'{v} {k} {s} ERROR {e}'
with ThreadPoolExecutor(jobs) as ex:
    for line in ex.map(run,tasks):print(line,flush=True)
