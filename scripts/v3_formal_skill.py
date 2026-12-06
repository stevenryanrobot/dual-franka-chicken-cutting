"""v3 formal runner for the skill-level methods (SM = RulePlanner, AG = GPTPlannerV3).

  bash ~/Documents/chicken_cutting/v3_jobs/launch.sh w1_S3_AG \
     'systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_formal_skill.py --suite S3 --method AG --workers 6'

Seeds (evidence/v3/PREREGISTRATION.md §3; dualcut.v3.scenarios.formal_trials is the same list):
  S1 70000-70029; S2 class k (S2_KINDS order, k=0..7) 71000+100k .. +4; S3 instruction j (j=1..3) 72000+100j .. +9
  (SM: first 3 seeds of each instruction).
Rules (V3_DESIGN §8.1/8.3):
  * refuses to run unless PREREGISTRATION.md is committed and the code tree is clean (git_commit without +dirty);
  * idempotent: a trial with result.json is skipped; a leftover <trial>.tmp/ (interrupted, no result) is deleted and
    the trial is run from the start; results are written to <trial>.tmp/ and renamed when complete (atomic);
  * output evidence/v3/formal/<suite>/<method>/<kind|instruction>/seed_<seed>/ : result.json, timeseries.csv.gz,
    frames.json, gpt_trace.json (AG), config.json, console.txt; overview.mp4 goes to
    ~/Documents/chicken_cutting/data_v3/formal_videos/<same relative path>/ (sha256 in result.json);
  * posthoc.capture_pre before the method acts and posthoc.probe_after at the end (S1/S2; S3 -> SKIPPED by the API);
  * an API failure is a failed trial (failure_reason API_ERROR), never re-run to pick results;
  * budget: the planner refuses requests at >= 4000 ledger lines (BUDGET_EXHAUSTED); the runner stops launching
    new AG trials once that happens.
--out-root lets the runner run from a clean worktree while writing into the main repository's evidence tree.
"""
import argparse,contextlib,io,json,os,shutil,subprocess,sys,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
REPO=Path(__file__).resolve().parents[1]
VIDEOS=Path.home()/'Documents/chicken_cutting/data_v3/formal_videos'

def git(*a):return subprocess.run(['git',*a],cwd=REPO,capture_output=True,text=True).stdout.strip()

def preflight(allow_unregistered=False):
    if not allow_unregistered and not git('log','--oneline','--','evidence/v3/PREREGISTRATION.md'):
        sys.exit('REFUSED: evidence/v3/PREREGISTRATION.md is not committed yet (formal seeds may not be run)')
    if git('status','--porcelain','--untracked-files=no'):
        sys.exit('REFUSED: tracked files are modified (dirty tree); run from a clean checkout/worktree')
    return git('rev-parse','HEAD')

def trials(suite,method,kinds=None):
    from dualcut.v3.scenarios import formal_trials
    return [t for t in formal_trials(suite,method) if not kinds or t['kind'] in kinds]

def run_trial(t,method,out_root):
    from dualcut.v3.skill_episode import run_skill_episode
    rel=Path(t['suite'])/method/t['kind']/f"seed_{t['seed']}";final=out_root/rel;tmp=final.with_name(final.name+'.tmp')
    if (final/'result.json').exists():return {'trial':str(rel),'skipped':True}
    if tmp.exists():shutil.rmtree(tmp)
    vtmp=VIDEOS/rel.parent/(rel.name+'.tmp')/'overview.mp4'
    if vtmp.parent.exists():shutil.rmtree(vtmp.parent)
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        r=run_skill_episode(t['overrides'],tmp,planner={'SM':'rule','AG':'gpt'}[method],suite=t['suite'],scenario_kind=t['kind'],
                            instruction_id=t['instruction_id'],goal=t['goal'],video=True,gpt_tag=f'formal/{rel}',
                            posthoc=True,video_path=vtmp,ts_gzip=True,extra={'trial_path':str(rel)})
    (tmp/'console.txt').write_text(buf.getvalue())
    vfinal=VIDEOS/rel/'overview.mp4'
    if vfinal.parent.exists():shutil.rmtree(vfinal.parent)
    vfinal.parent.parent.mkdir(parents=True,exist_ok=True);vtmp.parent.rename(vfinal.parent)
    res=json.loads((tmp/'result.json').read_text())
    if res.get('video'):res['video']['file']=str(vfinal)
    (tmp/'result.json').write_text(json.dumps(res,indent=2,ensure_ascii=False)+'\n')
    if final.exists():shutil.rmtree(final)     # only possible if a previous rename was interrupted without result.json
    tmp.rename(final)
    return {'trial':str(rel),'skipped':False,'success':r['success'],'failure_reason':r['failure_reason'],
            'gpt_calls':(r.get('gpt') or {}).get('calls')}

def main():
    a=argparse.ArgumentParser();a.add_argument('--suite',choices=['S1','S2','S3'],required=True)
    a.add_argument('--method',choices=['SM','AG'],required=True);a.add_argument('--kinds',nargs='*')
    a.add_argument('--workers',type=int,default=4);a.add_argument('--out-root',default=str(REPO/'evidence/v3/formal'))
    a.add_argument('--list',action='store_true',help='print the trial list and exit (no simulation)');a=a.parse_args()
    T=trials(a.suite,a.method,a.kinds)
    if a.list:
        for t in T:print(t['suite'],t['kind'],t['seed'])
        print(len(T),'trials');return
    commit=preflight();out_root=Path(a.out_root);out_root.mkdir(parents=True,exist_ok=True)
    if a.workers>10:sys.exit('cut_w1 limit: <= 10 simulation processes')
    print(f'{time.strftime("%F %T")} {a.suite}/{a.method}: {len(T)} trials, commit {commit}, out {out_root}',flush=True)
    stop=False
    with ProcessPoolExecutor(a.workers) as ex:
        futs={ex.submit(run_trial,t,a.method,out_root):t for t in T}
        for f in as_completed(futs):
            t=futs[f]
            try:r=f.result()
            except Exception as e:
                print(f'{time.strftime("%F %T")} ERROR {t["suite"]}/{t["kind"]}/{t["seed"]}: {type(e).__name__}: {e}',flush=True);stop=True;continue
            print(f'{time.strftime("%F %T")} {json.dumps(r,ensure_ascii=False)}',flush=True)
            if r.get('failure_reason')=='BUDGET_EXHAUSTED' and not stop:
                stop=True;print('BUDGET_EXHAUSTED: cancelling trials not yet started',flush=True)
                for g in futs:g.cancel()
    done=sum((out_root/a.suite/a.method/t['kind']/f"seed_{t['seed']}"/'result.json').exists() for t in T)
    print(f'{time.strftime("%F %T")} {done}/{len(T)} trials have results',flush=True)
    sys.exit(0 if done==len(T) else 1)

if __name__=='__main__':main()
