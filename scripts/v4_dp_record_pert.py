"""v4 (A6 additional variant): record SM demonstrations in DISTURBED scenes
(S2-class perturbations) for the "DP + perturbed demos" variant.

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G .venv/bin/python \
    scripts/v4_dp_record_pert.py --src ~/Documents/chicken_cutting/dfc_v4w3_record/src \
    --seeds 25000:25400 --workers 4 --out ~/Documents/chicken_cutting/data_v4/dp/demos_pert

Seeds: development range 25000+ (never test seeds 70000-79999). Scene of seed s:
s2_overrides(S2_KINDS[(s-25000) % 8], s) - the 8 preregistered S2 classes in rotation.
Same recorder / SM as the v3 demos (code = tag v3-prereg-r1, whose src is identical to
master; the default SM path is byte-identical to the frozen demo recorder, commit e839183).
Kept = SM COMPLETE and evaluator success (failures logged, never re-picked).
Resumable: seeds with an existing seed_<s>.json are skipped.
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
    from dualcut.v3.scenarios import s2_overrides,S2_KINDS
    from dualcut.v3.dp.recorder import record_demo
    kind=S2_KINDS[(seed-25000)%len(S2_KINDS)]
    out=Path(out);ov=s2_overrides(kind,seed)
    try:r=record_demo(ov,out/f'seed_{seed}.npz',out/f'seed_{seed}.json')
    except Exception as e:return _fail_record(out,seed,ov,e,kind)
    print(f"seed {seed} {kind}: kept={r['kept']} sim={r['sim_seconds']:.1f}s wall={r['wall_seconds']:.0f}s frames={r['n_frames']} fail={r['failure_reason']} src={r['dualcut_file']}",flush=True)
    return {k:r[k] for k in ('seed','kept','sim_seconds','wall_seconds','n_frames','failure_reason','sm_state','recoveries','git_commit')}|{'eval_success':r['eval']['success'],'kind':kind}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--seeds',required=True);ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--out',required=True);ap.add_argument('--src',required=True)
    a=ap.parse_args();lo,hi=map(int,a.seeds.split(':'));out=Path(os.path.expanduser(a.out));out.mkdir(parents=True,exist_ok=True)
    src=os.path.expanduser(a.src);assert lo>=25000 and hi<=25900,'pert demo seeds must be in 25000-25899'
    for tmp in out.glob('*.tmp'):tmp.unlink()
    t=time.perf_counter();log=out/'attempts.jsonl';total=0
    pending=[s for s in range(lo,hi) if not (out/f'seed_{s}.json').exists()]
    with get_context('spawn').Pool(a.workers) as pool:
        for r in pool.imap(one,[(s,str(out),src) for s in pending]):
            total+=1
            with log.open('a') as f:f.write(json.dumps(r)+'\n')
    print(f'done {total} seeds in {time.perf_counter()-t:.0f}s',flush=True)
