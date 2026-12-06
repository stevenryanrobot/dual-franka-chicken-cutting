"""DP formal experiment runner (V3_DESIGN §8.3/§8.4; seeds and scenarios per
evidence/v3/PREREGISTRATION.md, built with dualcut.v3.scenarios = the same
source cut_w1 uses for SM/AG).

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G .venv/bin/python \
     scripts/v3_dp_formal.py --suite S1 --method DPstate --workers 6

- Checkpoint: evidence/v3/dp/SELECTED.json (fixed by the selection rule; sha256 checked).
- Refuses to run on a dirty tree (the code checkout this script lives in) and
  before PREREGISTRATION.md is committed (--dev runs development seeds only,
  into a scratch directory, for smoke tests).
- Idempotent: trials with result.json are skipped; leftover .tmp directories
  are deleted and the trial re-run from scratch (an interrupted trial has no result).
- Trial dir: <main checkout>/evidence/v3/formal/<suite>/<method>/<kind|instruction>/seed_<s>/
  (result.json, timeseries.csv.gz, frames.json, dp_log.json); video outside git:
  ~/Documents/chicken_cutting/data_v3/formal_videos/<same relative path>/overview.mp4.
- S1/S2: posthoc.capture_pre at the start and posthoc.probe_after at the end
  (cut_w3); S3: capture_pre only (probe_after returns SKIPPED for non-halves tasks).
"""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
from multiprocessing import get_context
os.environ.setdefault('MUJOCO_GL','egl')
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
MAIN=Path(os.path.expanduser('~/Documents/chicken_cutting/dual_franka_cutting'))
VID=Path(os.path.expanduser('~/Documents/chicken_cutting/data_v3/formal_videos'))
S3_PER_INSTRUCTION=3        # SM / DP: the first 3 seeds of each instruction

def trials(suite,dev=False):
    """[(kind_or_instruction, seed, overrides, task)] in the preregistered order."""
    from dualcut.v3 import scenarios as SC
    out=[]
    if dev:      # development seeds (40000-49999): smoke only
        out=[('normal',s,SC.train_overrides(s),'halves') for s in (40300,40301)]
        return out
    if suite=='S1':
        out=[('normal',s,SC.train_overrides(s),'halves') for s in range(70000,70030)]
    elif suite=='S2':
        for k,kind in enumerate(SC.S2_KINDS):
            out+=[(kind,s,SC.s2_overrides(kind,s),'halves') for s in range(71000+100*k,71000+100*k+5)]
    elif suite=='S3':
        for j,ins in enumerate(SC.S3_INSTRUCTIONS,start=1):
            out+=[(ins,s,SC.s3_overrides(ins,s),ins) for s in range(72000+100*j,72000+100*j+S3_PER_INSTRUCTION)]
    else:raise ValueError(suite)
    # PREREGISTRATION §7c: round-robin over cells (1st seed of every cell, then the 2nd, ...),
    # cells and seeds in the preregistered order -> any cut-off leaves cell N within 1 of each other.
    cells=[];rank={}
    for t in out:
        if t[0] not in rank:rank[t[0]]=0;cells.append(t[0])
        rank[t[0]]+=1
    pos={};keyed=[]
    for t in out:
        i=pos.get(t[0],0);pos[t[0]]=i+1;keyed.append(((i,cells.index(t[0])),t))
    return [t for _,t in sorted(keyed,key=lambda x:x[0])]

def one(job):
    import torch;torch.set_num_threads(1)
    from dualcut.v3.dp.episode import run_trial
    method,suite,kind,seed,ov,task,ckpt,d,vid,sel=job
    r=run_trial(method,ckpt,ov,d,suite=suite,scenario_kind=kind if suite!='S3' else 'S3_instruction',
                instruction_id=task if suite=='S3' else None,task=task,video_path=vid,posthoc=True,repo_root=ROOT,
                extra={'dp_selected':sel,'dp_note':'DP has no instruction input: S3 runs the unchanged policy; the evaluator judges the instruction target' if suite=='S3' else None})
    print(f"{method} {suite} {kind} seed {seed}: success={r['success']} ended={r['ended_by']} wd={r['watchdog']} sim={r['sim_seconds']:.1f}s "
          f"wall={r['wall_seconds']:.0f}s broken={r['eval']['broken_links_total']} probe={(r.get('posthoc_probe') or {}).get('status')} "
          f"lat={r['dp']['latency_ms_mean']:.1f}ms",flush=True)
    return r['success']

def clean_tree():
    st=subprocess.run(['git','status','--porcelain','--untracked-files=no'],cwd=ROOT,capture_output=True,text=True).stdout.strip()
    return st==''

def prereg_committed():
    out=subprocess.run(['git','log','--oneline','--','evidence/v3/PREREGISTRATION.md'],cwd=MAIN,capture_output=True,text=True).stdout.strip()
    return bool(out)

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--suite',choices=['S1','S2','S3'],required=True)
    ap.add_argument('--method',choices=['DPstate','DPimage'],required=True);ap.add_argument('--workers',type=int,default=6)
    ap.add_argument('--dev',action='store_true',help='development seeds into --out (smoke test)');ap.add_argument('--out',default=None)
    ap.add_argument('--selected',default=str(MAIN/'evidence/v3/dp/SELECTED.json'))
    a=ap.parse_args()
    if not clean_tree():sys.exit(f'refusing to run: {ROOT} has uncommitted changes (formal trials need a clean commit)')
    if not a.dev and not prereg_committed():sys.exit('refusing to run: evidence/v3/PREREGISTRATION.md is not committed yet')
    sel=json.loads(Path(a.selected).read_text())[a.method]
    from dualcut.v3.dp.episode import sha256
    if sha256(sel['file'])!=sel['sha256']:sys.exit(f"checkpoint {sel['file']} does not match SELECTED.json sha256")
    base=Path(a.out) if a.dev else MAIN/'evidence/v3/formal'
    vbase=(Path(a.out)/'videos') if a.dev else VID
    import shutil
    jobs=[]
    EXCLUDED={('S1',70007)}   # DEVIATIONS D3: scene cannot be built for any method (ValueError in Config/Simulation), excluded for all methods
    for kind,seed,ov,task in trials(a.suite,a.dev):
        if not a.dev and (a.suite,seed) in EXCLUDED:print(f'skip {a.suite} seed {seed}: excluded (DEVIATIONS D3)',flush=True);continue
        rel=Path(a.suite)/a.method/kind/f'seed_{seed}';d=base/rel
        tmp=d.with_name(d.name+'.tmp')
        if (d/'result.json').exists():continue
        if tmp.exists():shutil.rmtree(tmp)
        jobs.append((a.method,a.suite,kind,seed,ov,task,sel['file'],str(d),str(vbase/rel/'overview.mp4'),sel))
    print(f'{a.method} {a.suite}: {len(jobs)} trials to run (code {ROOT}, checkpoint {sel["file"]})',flush=True);t=time.perf_counter()
    if jobs:
        with get_context('spawn').Pool(a.workers,maxtasksperchild=2) as pool:
            res=list(pool.imap(one,jobs,chunksize=1))      # submitted in the round-robin order
        print(f'done: {sum(res)}/{len(res)} successes in this invocation, {time.perf_counter()-t:.0f}s',flush=True)
