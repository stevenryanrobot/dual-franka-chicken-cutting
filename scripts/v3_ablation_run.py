"""Ablation G formal runner (groups A fixed feed / B = SM admittance / C = AG gpt-6.2-sol).

  bash ~/Documents/chicken_cutting/v3_jobs/launch.sh w4_G \
     'systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_ablation_run.py --workers 6'

Trials: dualcut.v3.ablation.g_trials() = 3 groups x 4 scenes x 10 seeds, scene k (G_SCENES order) seeds
73000+100k .. +9, the SAME seeds in every group; submitted round robin (seed index i of every
(group, scene) cell before index i+1) so the N per cell stays balanced if the run is cut short.
Rules (V3_DESIGN §8.1/8.3, same as scripts/v3_formal_skill.py):
  * refuses unless evidence/v3/PREREGISTRATION.md is committed, the tracked tree is clean (no +dirty commit)
    and cut_w3 has declared W3_POSTHOC_READY;
  * idempotent: trials with result.json are skipped; a leftover <trial>.tmp/ is deleted and run from the start;
    results are written into <trial>.tmp/ and renamed when complete (atomic);
  * output evidence/v3/formal/G/<A|B|C>/<scene>/seed_<seed>/ : result.json, timeseries.csv.gz, frames.json,
    config.json, console.txt, gpt_trace.json (C); overview.mp4 -> ~/Documents/chicken_cutting/data_v3/formal_videos/G/...;
  * posthoc.capture_pre before the method acts, posthoc.probe_after at the end (evaluator-side, all groups);
  * failed trials are kept; API errors are failed trials (API_ERROR); BUDGET_EXHAUSTED stops new C trials.
Round 2 (v4, --round 2): seeds 73000+100k+10+i (PREREGISTRATION §1b, k=2); requires evidence/v4/PREREGISTRATION_r2.md
committed and tag v4-prereg-r2 in HEAD's history; default output evidence/v4/formal/G/, videos
~/Documents/chicken_cutting/data_v4/formal_videos/G/; scenes listed as not buildable by the committed round-2 scene-build
check are skipped (excluded for every group). Round 1 behaviour is unchanged.
--smoke SEED: one development-seed episode per group (G_nominal scene, seed 44000-44099) into
evidence/v3/dev/G_smoke/ (no preregistration / clean-tree requirement; development seeds only).
"""
import argparse,contextlib,io,json,os,shutil,subprocess,sys,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
REPO=Path(__file__).resolve().parents[1]
VIDEOS=Path.home()/'Documents/chicken_cutting/data_v3/formal_videos'
W3_STATUS=Path.home()/'Documents/chicken_cutting/workers/v3/full/cut_w3_STATUS.md'
MAX_WORKERS=6

def git(*a):return subprocess.run(['git',*a],cwd=REPO,capture_output=True,text=True).stdout.strip()

def preflight(round_k=1):
    if round_k>=2:
        from dualcut.v3.rounds import check_registered
        msg=check_registered(REPO,round_k)
        if msg:sys.exit(msg)
    elif not git('log','--oneline','--','evidence/v3/PREREGISTRATION.md'):
        sys.exit('REFUSED: evidence/v3/PREREGISTRATION.md is not committed yet (formal seeds may not be run)')
    if git('status','--porcelain','--untracked-files=no'):
        sys.exit('REFUSED: tracked files are modified (dirty tree); run from a clean checkout/worktree')
    if not (W3_STATUS.exists() and 'W3_POSTHOC_READY' in W3_STATUS.read_text()):
        sys.exit('REFUSED: cut_w3 has not declared W3_POSTHOC_READY')
    return git('rev-parse','HEAD')

def run_trial(t,out_root,videos_root,suite='G',dev=False):
    from dualcut.v3.ablation import run_group,g_overrides
    from dualcut.v3.agentic import GOAL_HALVES
    rel=Path(t['group'])/t['scene']/f"seed_{t['seed']}";final=out_root/rel;tmp=final.with_name(final.name+'.tmp')
    if (final/'result.json').exists():return {'trial':str(rel),'skipped':True}
    if tmp.exists():shutil.rmtree(tmp)
    vtmp=videos_root/rel.parent/(rel.name+'.tmp')/'overview.mp4'
    if vtmp.parent.exists():shutil.rmtree(vtmp.parent)
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        r=run_group(t['group'],g_overrides(t['scene'],t['seed']),tmp,suite=suite,scenario_kind=t['scene'],
                    instruction_id='halves',goal=GOAL_HALVES,video=True,gpt_tag=f"{'dev' if dev else ('formal' if t.get('round',1)==1 else 'formal_r%d'%t['round'])}/G/{rel}",
                    posthoc=True,video_path=vtmp,ts_gzip=True,
                    extra={'trial_path':f'G/{rel}',**({'test_round':t['round']} if t.get('round',1)>=2 else {})})
    (tmp/'console.txt').write_text(buf.getvalue())
    vfinal=videos_root/rel/'overview.mp4'
    if vfinal.parent.exists():shutil.rmtree(vfinal.parent)
    vfinal.parent.parent.mkdir(parents=True,exist_ok=True)
    if vtmp.parent.exists():vtmp.parent.rename(vfinal.parent)
    res=json.loads((tmp/'result.json').read_text())
    if res.get('video'):res['video']['file']=str(vfinal)
    p=tmp/'result.json.part';p.write_text(json.dumps(res,indent=2,ensure_ascii=False)+'\n');p.replace(tmp/'result.json')
    if final.exists():shutil.rmtree(final)     # only after an interrupted rename (no result.json)
    tmp.rename(final)
    return {'trial':str(rel),'skipped':False,'success':r['success'],'failure_reason':r['failure_reason'],
            'gpt_calls':(r.get('gpt') or {}).get('calls')}

def main():
    a=argparse.ArgumentParser();a.add_argument('--workers',type=int,default=MAX_WORKERS)
    a.add_argument('--out-root',default=None,help='default: evidence/v3/formal/G (round 1), evidence/v4/formal/G (round 2)')
    a.add_argument('--round',type=int,default=1,help='test round k (PREREGISTRATION §1b)')
    a.add_argument('--groups',nargs='*',default=['A','B','C']);a.add_argument('--scenes',nargs='*')
    a.add_argument('--smoke',type=int,help='development seed (44000-44099): one G_nominal episode per group')
    a.add_argument('--list',action='store_true');a=a.parse_args()
    from dualcut.v3.ablation import g_trials,G_SCENES
    if a.workers>MAX_WORKERS:sys.exit(f'cut_w4 limit: <= {MAX_WORKERS} simulation processes')
    if a.smoke is not None:
        if not 44000<=a.smoke<=44099:sys.exit('smoke: cut_w4 development seeds are 44000-44099')
        T=[{'group':g,'scene':'G_nominal','seed':a.smoke,'index':0} for g in a.groups]
        out_root=REPO/'evidence/v3/dev/G_smoke';videos=Path.home()/'Documents/chicken_cutting/data_v3/dev_videos/G_smoke'
        suite='G_smoke';commit=git('rev-parse','HEAD')
    else:
        from dualcut.v3.rounds import info,excluded
        R=info(a.round)
        T=[{**t,'round':a.round} for t in g_trials(a.round) if t['group'] in a.groups and (not a.scenes or t['scene'] in a.scenes)]
        EX=excluded(REPO,a.round)
        for t in [t for t in T if ('G',t['scene'],t['seed']) in EX]:
            print(f"skip G/{t['group']}/{t['scene']}/{t['seed']}: scene not buildable (round {a.round} scene-build check; excluded for every group)",flush=True)
        T=[t for t in T if ('G',t['scene'],t['seed']) not in EX]
        if a.list:
            for t in T:print(t['index'],t['group'],t['scene'],t['seed'])
            print(len(T),'trials');return
        commit=preflight(a.round);out_root=Path(a.out_root or REPO/(R['formal']+'/G'));videos=(VIDEOS if a.round==1 else R['videos'])/'G';suite='G'
    out_root.mkdir(parents=True,exist_ok=True)
    print(f'{time.strftime("%F %T")} {suite}: {len(T)} trials, commit {commit}, out {out_root}',flush=True)
    stop_c=False;errors=0
    with ProcessPoolExecutor(a.workers) as ex:
        futs={ex.submit(run_trial,t,out_root,videos,suite,a.smoke is not None):t for t in T}
        for f in as_completed(futs):
            t=futs[f]
            try:r=f.result()
            except Exception as e:
                errors+=1;print(f'{time.strftime("%F %T")} ERROR {t}: {type(e).__name__}: {e}',flush=True);continue
            print(f'{time.strftime("%F %T")} {json.dumps(r,ensure_ascii=False)}',flush=True)
            if r.get('failure_reason')=='BUDGET_EXHAUSTED' and not stop_c:
                stop_c=True;print('BUDGET_EXHAUSTED: cancelling group-C trials not yet started',flush=True)
                for g,tt in futs.items():
                    if tt['group']=='C':g.cancel()
    done=sum((out_root/t['group']/t['scene']/f"seed_{t['seed']}"/'result.json').exists() for t in T)
    print(f'{time.strftime("%F %T")} {done}/{len(T)} trials have results, {errors} runner errors',flush=True)
    sys.exit(0 if done==len(T) else 1)

if __name__=='__main__':main()
