"""v4 copy of scripts/v3_dp_record.py: identical recording; only (1) --src selects the code checkout
(the frozen v3 recorder worktree) and (2) a per-seed exception is logged as that seed's failed attempt
instead of aborting the pool. Record SM demonstrations for the DP baselines (parallel, one process per seed).

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G \
    .venv/bin/python scripts/v3_dp_record.py --seeds 20000:20030 --workers 10 \
    --out ~/Documents/chicken_cutting/data_v3/dp/demos [--target-kept 200]
Seeds: training demos 20000-29999, DP validation demos 30000-30999 (V3_DESIGN §0).
Resumable: seeds with an existing seed_<s>.json are skipped (the json is written
atomically, last). With --target-kept N, seeds are consumed in order from lo
(never skipping a seed) until N demos in --out are kept (successes), hi = cap.
"""
import argparse,json,os,sys,time
from pathlib import Path
from multiprocessing import get_context
os.environ.setdefault('MUJOCO_GL','egl')

def _fail_record(out,seed,overrides,e,kind=None):
    """v4 (exception handling only): a seed whose scene cannot be built / whose recording raises is
    logged as a failed attempt (kept=False) with the error - never retried, never replaced."""
    import traceback,subprocess
    j={'seed':seed,'overrides':overrides,'kept':False,'success':False,'failure_reason':f'EXCEPTION: {type(e).__name__}: {e}',
       'exception':traceback.format_exc(),'sim_seconds':0.,'wall_seconds':0.,'n_frames':0,'sm_state':None,'recoveries':0,
       'git_commit':None,'eval':{'success':False},'scene_build_error':'stiffness too high' in str(e) or 'Config' in traceback.format_exc()}
    if kind:j['kind']=kind
    p=Path(out)/f'seed_{seed}.json';tmp=p.with_name(p.name+'.tmp');tmp.write_text(json.dumps(j,indent=1,default=str)+'\n');os.replace(tmp,p)
    print(f"seed {seed}{' '+kind if kind else ''}: kept=False EXCEPTION {type(e).__name__}: {e}",flush=True)
    return {k:j[k] for k in ('seed','kept','sim_seconds','wall_seconds','n_frames','failure_reason','sm_state','recoveries','git_commit')}|{'eval_success':False}|({'kind':kind} if kind else {})

def one(args):
    seed,out,src=args
    sys.path.insert(0,src)
    from dualcut.v3.scenarios import train_overrides
    from dualcut.v3.dp.recorder import record_demo
    out=Path(out);ov=train_overrides(seed)
    try:r=record_demo(ov,out/f'seed_{seed}.npz',out/f'seed_{seed}.json')
    except Exception as e:return _fail_record(out,seed,ov,e)
    print(f"seed {seed}: kept={r['kept']} sim={r['sim_seconds']:.1f}s wall={r['wall_seconds']:.0f}s frames={r['n_frames']} fail={r['failure_reason']} src={r['dualcut_file']}",flush=True)
    return {k:r[k] for k in ('seed','kept','sim_seconds','wall_seconds','n_frames','failure_reason','sm_state','recoveries','git_commit')}|{'eval_success':r['eval']['success']}

def n_kept(out):
    k=0
    for j in out.glob('seed_*.json'):
        try:k+=bool(json.loads(j.read_text()).get('kept'))
        except Exception:pass
    return k

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--seeds',required=True);ap.add_argument('--workers',type=int,default=10);ap.add_argument('--out',required=True)
    ap.add_argument('--target-kept',type=int,default=None);ap.add_argument('--src',required=True)
    a=ap.parse_args();lo,hi=map(int,a.seeds.split(':'));out=Path(os.path.expanduser(a.out));out.mkdir(parents=True,exist_ok=True)
    src=os.path.expanduser(a.src);sys.path.insert(0,src);import dualcut;print('dualcut from',dualcut.__file__,flush=True)
    for tmp in out.glob('*.tmp'):tmp.unlink()          # leftovers of an interrupted write
    t=time.perf_counter();log=out/'attempts.jsonl';total=0
    with get_context('spawn').Pool(a.workers) as pool:
        while True:
            pending=[s for s in range(lo,hi) if not (out/f'seed_{s}.json').exists()]
            if a.target_kept is not None:
                need=a.target_kept-n_kept(out)
                if need<=0:break
                pending=pending[:need]
            if not pending:break
            for r in pool.imap_unordered(one,[(s,str(out),src) for s in pending]):
                total+=1
                with log.open('a') as f:f.write(json.dumps(r)+'\n')
            if a.target_kept is None:break
    print(f'done {total} seeds in {time.perf_counter()-t:.0f}s; kept in dir {n_kept(out)}',flush=True)
    if a.target_kept is not None and n_kept(out)<a.target_kept:sys.exit(2)
