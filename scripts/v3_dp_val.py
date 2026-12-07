"""DP validation rollouts for checkpoint / variant selection
(evidence/v3/dp/SELECTION_RULE.md): every candidate of the given variants on
train_overrides(s), s = 30500..30519. Resumable: finished trials (result.json)
are skipped, leftover .tmp directories re-run.

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G .venv/bin/python \
     scripts/v3_dp_val.py --runs DPstate_V0 DPimage_V0 --workers 12
Trials: ~/Documents/chicken_cutting/data_v3/dp/val_rollouts/<run>/<cand>_<iter>/seed_<s>/
Summary (git): evidence/v3/dp/val_rollouts/<run>.json
"""
import argparse,json,os,sys,time
from pathlib import Path
from multiprocessing import get_context
os.environ.setdefault('MUJOCO_GL','egl')
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
DATA=Path(os.path.expanduser(os.environ.get('DP_DATA','~/Documents/chicken_cutting/data_v3/dp')))
EV=Path(os.path.expanduser(os.environ.get('DP_EV','~/Documents/chicken_cutting/dual_franka_cutting/evidence/v3/dp')))   # main checkout (runs may execute in a frozen worktree); v4: DP_DATA=data_v4/dp DP_EV=<worktree>/evidence/v4/dp
VAL_SEEDS=range(30500,30520)

def one(job):
    import torch;torch.set_num_threads(1)
    from dualcut.v3.scenarios import train_overrides
    from dualcut.v3.dp.episode import run_trial
    run,cand,ckpt,seed,d=job
    for attempt in range(20):
        try:
            r=run_trial(run.split('_')[0],ckpt,train_overrides(seed),d,suite='DP_val',scenario_kind='normal',
                        extra={'dp_run':run,'candidate':cand});break
        except Exception as e:     # CUDA OOM while trainings share the GPU: the interrupted trial has no
            if 'out of memory' not in str(e).lower():raise    # result; it restarts from scratch (same scene, same sampler seed)
            print(f'{run} {cand} seed {seed}: CUDA OOM, retry {attempt+1} in 60 s',flush=True)
            import gc;gc.collect();torch.cuda.empty_cache();time.sleep(60)
    else:raise RuntimeError(f'{run} {cand} seed {seed}: CUDA OOM 20 times')
    print(f"{run} {cand} seed {seed}: success={r['success']} ended={r['ended_by']} sim={r['sim_seconds']:.1f}s wall={r['wall_seconds']:.0f}s "
          f"broken={r['eval']['broken_links_total']} wd={r['watchdog']}",flush=True)
    return run,cand

def summarize(run,cands=('best','last','mid')):
    s=json.loads((EV/run/'summary.json').read_text());out={'run':run,'seeds':list(VAL_SEEDS),'candidates':[]}
    for c in s['candidates']:
        if c['name'] not in cands:continue
        tag=f"{c['name']}_{c['iter']}";trials=[]
        for seed in VAL_SEEDS:
            p=DATA/'val_rollouts'/run/tag/f'seed_{seed}'/'result.json'
            if not p.exists():continue
            r=json.loads(p.read_text())
            trials.append({'seed':seed,'success':r['success'],'ended_by':r['ended_by'],'watchdog':r['watchdog'],'sim_seconds':r['sim_seconds'],
                           'broken_links':r['eval']['broken_links_total'],'valid_pieces':r['eval']['valid_pieces'],'extra_strips':r['eval']['extra_strips'],
                           'peak_knife_force_N':r['peak_knife_force_N'],'latency_ms_mean':r['dp']['latency_ms_mean'],'git_commit':r['git_commit'],
                           'checkpoint_sha256':r['checkpoint_sha256']})
        out['candidates'].append({**c,'tag':tag,'n_trials':len(trials),'successes':sum(t['success'] for t in trials),'trials':trials})
    p=EV/'val_rollouts'/f'{run}.json';p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(out,indent=1,default=float)+'\n');return out

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--runs',nargs='+',required=True);ap.add_argument('--workers',type=int,default=12)
    ap.add_argument('--cands',nargs='+',default=['best','last','mid'],help='candidate names to roll out (time-reduced: best last)')
    a=ap.parse_args();jobs=[]
    for run in a.runs:
        s=json.loads((EV/run/'summary.json').read_text())
        for c in s['candidates']:
            if c['name'] not in a.cands:continue
            for seed in VAL_SEEDS:
                d=DATA/'val_rollouts'/run/f"{c['name']}_{c['iter']}"/f'seed_{seed}'
                if not (d/'result.json').exists():jobs.append((run,c['name'],c['file'],seed,str(d)))
    print(f'{len(jobs)} trials to run',flush=True);t=time.perf_counter()
    if jobs:
        with get_context('spawn').Pool(a.workers,maxtasksperchild=4) as pool:
            for _ in pool.imap_unordered(one,jobs):pass
    for run in a.runs:
        o=summarize(run,a.cands);print(run,[(c['tag'],c['successes'],c['n_trials']) for c in o['candidates']],flush=True)
    print(f'done in {time.perf_counter()-t:.0f}s',flush=True)
