"""Record SM demonstrations for the DP baselines (parallel, one process per seed).

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G \
    .venv/bin/python scripts/v3_dp_record.py --seeds 20000:20030 --workers 10 \
    --out ~/Documents/chicken_cutting/data_v3/dp/demos
Seeds: training demos 20000-29999, DP validation demos 30000-30999 (V3_DESIGN §0).
"""
import argparse,json,os,sys,time
from pathlib import Path
from multiprocessing import get_context
os.environ.setdefault('MUJOCO_GL','egl')
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))

def one(args):
    seed,out=args
    from dualcut.v3.scenarios import train_overrides
    from dualcut.v3.dp.recorder import record_demo
    out=Path(out);r=record_demo(train_overrides(seed),out/f'seed_{seed}.npz',out/f'seed_{seed}.json')
    print(f"seed {seed}: kept={r['kept']} sim={r['sim_seconds']:.1f}s wall={r['wall_seconds']:.0f}s frames={r['n_frames']} fail={r['failure_reason']}",flush=True)
    return {k:r[k] for k in ('seed','kept','sim_seconds','wall_seconds','n_frames','failure_reason','sm_state','recoveries')}|{'eval_success':r['eval']['success']}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--seeds',required=True);ap.add_argument('--workers',type=int,default=10);ap.add_argument('--out',required=True)
    a=ap.parse_args();lo,hi=map(int,a.seeds.split(':'));out=Path(os.path.expanduser(a.out));out.mkdir(parents=True,exist_ok=True)
    todo=[(s,str(out)) for s in range(lo,hi) if not (out/f'seed_{s}.json').exists()]
    t=time.perf_counter()
    with get_context('spawn').Pool(a.workers) as pool:res=list(pool.imap_unordered(one,todo))
    log=out/'attempts.jsonl'
    with log.open('a') as f:
        for r in sorted(res,key=lambda r:r['seed']):f.write(json.dumps(r)+'\n')
    print(f'done {len(res)} seeds in {time.perf_counter()-t:.0f}s; kept {sum(r["kept"] for r in res)}')
