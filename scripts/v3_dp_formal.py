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
- Round 2 (v4, --round 2): seeds = PREREGISTRATION §1b with k=2 (dualcut.v3.scenarios.formal_seeds: S1 70100-70129,
  S2 class c 71010+100c..+4, S3 instruction j 72010+100j..+2); requires evidence/v4/PREREGISTRATION_r2.md committed in
  THIS checkout and tag v4-prereg-r2 in its history (dualcut.v3.rounds); output <main checkout>/evidence/v4/formal/...,
  videos ~/Documents/chicken_cutting/data_v4/formal_videos/...; scenes the committed round-2 scene-build check lists as
  not buildable are skipped for every method; --selected defaults to <main>/evidence/v4/dp/SELECTED.json if it exists.
  Round 1 behaviour is unchanged.
"""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
from multiprocessing import get_context
os.environ.setdefault('MUJOCO_GL','egl')
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
MAIN=Path(os.path.expanduser('~/Documents/chicken_cutting/dual_franka_cutting'))
VID=Path(os.path.expanduser('~/Documents/chicken_cutting/data_v3/formal_videos'))
S3_PER_INSTRUCTION=3        # SM / DP: the first 3 seeds of each instruction

def trials(suite,dev=False,round_k=1):
    """[(kind_or_instruction, seed, overrides, task)] in the preregistered order."""
    from dualcut.v3 import scenarios as SC
    out=[]
    if dev:      # development seeds (40000-49999): smoke only
        out=[('normal',s,SC.train_overrides(s),'halves') for s in (40300,40301)]
        return out
    if suite=='S1':
        out=[('normal',s,SC.train_overrides(s),'halves') for s in SC.formal_seeds('S1',0,round_k)]
    elif suite=='S2':
        for k,kind in enumerate(SC.S2_KINDS):
            out+=[(kind,s,SC.s2_overrides(kind,s),'halves') for s in SC.formal_seeds('S2',k,round_k)]
    elif suite=='S3':
        for j,ins in enumerate(SC.S3_INSTRUCTIONS,start=1):
            out+=[(ins,s,SC.s3_overrides(ins,s),ins) for s in SC.formal_seeds('S3',j,round_k)[:S3_PER_INSTRUCTION]]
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
    method,suite,kind,seed,ov,task,ckpt,d,vid,sel=job[:10];round_k=job[10] if len(job)>10 else 1
    r=run_trial(method,ckpt,ov,d,suite=suite,scenario_kind=kind if suite!='S3' else 'S3_instruction',
                instruction_id=task if suite=='S3' else None,task=task,video_path=vid,posthoc=True,repo_root=ROOT,
                extra={'dp_selected':sel,'dp_note':'DP has no instruction input: S3 runs the unchanged policy; the evaluator judges the instruction target' if suite=='S3' else None,**({'test_round':round_k} if round_k>=2 else {})})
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
    # --method DPimage_pert: v4 ADDITIONAL variant (perturbed demos); the model kind comes from the checkpoint meta
    ap.add_argument('--method',choices=['DPstate','DPimage','DPimage_pert'],required=True);ap.add_argument('--workers',type=int,default=6)
    ap.add_argument('--dev',action='store_true',help='development seeds into --out (smoke test)');ap.add_argument('--out',default=None)
    ap.add_argument('--selected',default=None,help='default: <main>/evidence/v3/dp/SELECTED.json (round 1); round 2: <main>/evidence/v4/dp/SELECTED.json if it exists, else the v3 file')
    ap.add_argument('--round',type=int,default=1,help='test round k (PREREGISTRATION §1b)')
    a=ap.parse_args()
    if a.selected is None:
        v4sel=MAIN/'evidence/v4/dp/SELECTED.json'
        a.selected=str(v4sel if a.round>=2 and v4sel.exists() else MAIN/'evidence/v3/dp/SELECTED.json')
    if not clean_tree():sys.exit(f'refusing to run: {ROOT} has uncommitted changes (formal trials need a clean commit)')
    if a.round>=2 and not a.dev:
        from dualcut.v3.rounds import check_registered
        msg=check_registered(ROOT,a.round)
        if msg:sys.exit(msg)
    elif not a.dev and not prereg_committed():sys.exit('refusing to run: evidence/v3/PREREGISTRATION.md is not committed yet')
    sel=json.loads(Path(a.selected).read_text())[a.method]
    from dualcut.v3.dp.episode import sha256
    if sha256(sel['file'])!=sel['sha256']:sys.exit(f"checkpoint {sel['file']} does not match SELECTED.json sha256")
    from dualcut.v3.rounds import info,excluded
    R=info(a.round)
    base=Path(a.out) if a.dev else MAIN/R['formal']
    vbase=(Path(a.out)/'videos') if a.dev else (VID if a.round==1 else R['videos'])
    EXR=set() if a.dev else excluded(ROOT,a.round)      # round >= 2: committed scene-build check
    import shutil
    jobs=[]
    EXCLUDED={('S1',70007)}   # DEVIATIONS D3: scene cannot be built for any method (ValueError in Config/Simulation), excluded for all methods
    for kind,seed,ov,task in trials(a.suite,a.dev,a.round):
        if not a.dev and a.round==1 and (a.suite,seed) in EXCLUDED:print(f'skip {a.suite} seed {seed}: excluded (DEVIATIONS D3)',flush=True);continue
        if (a.suite,kind,seed) in EXR:print(f'skip {a.suite}/{kind}/{seed}: scene not buildable (round {a.round} scene-build check; excluded for every method)',flush=True);continue
        rel=Path(a.suite)/a.method/kind/f'seed_{seed}';d=base/rel
        tmp=d.with_name(d.name+'.tmp')
        if (d/'result.json').exists():continue
        if tmp.exists():shutil.rmtree(tmp)
        jobs.append((a.method,a.suite,kind,seed,ov,task,sel['file'],str(d),str(vbase/rel/'overview.mp4'),sel)+((a.round,) if a.round>=2 else ()))
    print(f'{a.method} {a.suite}: {len(jobs)} trials to run (code {ROOT}, checkpoint {sel["file"]})',flush=True);t=time.perf_counter()
    if jobs:
        with get_context('spawn').Pool(a.workers,maxtasksperchild=2) as pool:
            res=list(pool.imap(one,jobs,chunksize=1))      # submitted in the round-robin order
        print(f'done: {sum(res)}/{len(res)} successes in this invocation, {time.perf_counter()-t:.0f}s',flush=True)
