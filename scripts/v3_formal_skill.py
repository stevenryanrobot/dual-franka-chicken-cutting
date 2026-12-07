"""v3 formal runner for the skill-level methods (SM = RulePlanner, AG = GPTPlannerV3).

  bash ~/Documents/chicken_cutting/v3_jobs/launch.sh w1_S3_AG \
     'systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_formal_skill.py --suite S3 --method AG --workers 6'

Seeds (evidence/v3/PREREGISTRATION.md §3; dualcut.v3.scenarios.formal_trials is the same list):
  test round k (--round, default 1): S1 70000+100(k-1)+i (i<30); S2 class c (S2_KINDS order) 71000+100c+10(k-1)+i
  (i<5); S3 instruction j (j=1..3) 72000+100j+10(k-1)+i (i<10; SM: first 3). Trials run in rotation (seed index first).
  AG uses gpt-6-astra (refuses another OPENAI_MODEL).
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
Round 2 (v4, --round 2): requires evidence/v4/PREREGISTRATION_r2.md committed and tag v4-prereg-r2 in HEAD's history
(dualcut.v3.rounds), default output evidence/v4/formal/, videos ~/Documents/chicken_cutting/data_v4/formal_videos/,
and skips the scenes the committed round-2 scene-build check lists as not buildable (PREREGISTRATION_r2: excluded for
every method, no replacement). Round 1 behaviour is unchanged.
"""
import argparse,contextlib,io,json,os,shutil,subprocess,sys,time
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
REPO=Path(__file__).resolve().parents[1]
VIDEOS=Path.home()/'Documents/chicken_cutting/data_v3/formal_videos'

def git(*a):return subprocess.run(['git',*a],cwd=REPO,capture_output=True,text=True).stdout.strip()

def preflight(allow_unregistered=False,round_k=1):
    if round_k>=2:
        from dualcut.v3.rounds import check_registered
        msg=check_registered(REPO,round_k)
        if msg:sys.exit(msg)
    elif not allow_unregistered and not git('log','--oneline','--','evidence/v3/PREREGISTRATION.md'):
        sys.exit('REFUSED: evidence/v3/PREREGISTRATION.md is not committed yet (formal seeds may not be run)')
    if git('status','--porcelain','--untracked-files=no'):
        sys.exit('REFUSED: tracked files are modified (dirty tree); run from a clean checkout/worktree')
    return git('rev-parse','HEAD')

FORMAL_MODEL='gpt-6-astra'

def trials(suite,method,kinds=None,round_k=1):
    from dualcut.v3.scenarios import formal_trials
    return [t for t in formal_trials(suite,method,round_k) if not kinds or t['kind'] in kinds]

def run_trial(t,method,out_root,videos=VIDEOS):
    from dualcut.v3.skill_episode import run_skill_episode
    rel=Path(t['suite'])/method/t['kind']/f"seed_{t['seed']}";final=out_root/rel;tmp=final.with_name(final.name+'.tmp')
    if (final/'result.json').exists():return {'trial':str(rel),'skipped':True}
    if tmp.exists():shutil.rmtree(tmp)
    vtmp=videos/rel.parent/(rel.name+'.tmp')/'overview.mp4'
    if vtmp.parent.exists():shutil.rmtree(vtmp.parent)
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        r=run_skill_episode(t['overrides'],tmp,planner={'SM':'rule','AG':'gpt'}[method],suite=t['suite'],scenario_kind=t['kind'],
                            instruction_id=t['instruction_id'],goal=t['goal'],video=True,gpt_tag=(f'formal/{rel}' if t['round']==1 else f"formal_r{t['round']}/{rel}"),
                            posthoc=True,video_path=vtmp,ts_gzip=True,extra={'trial_path':str(rel),'test_round':t['round']})
    (tmp/'console.txt').write_text(buf.getvalue())
    vfinal=videos/rel/'overview.mp4'
    if vfinal.parent.exists():shutil.rmtree(vfinal.parent)
    vfinal.parent.parent.mkdir(parents=True,exist_ok=True);vtmp.parent.rename(vfinal.parent)
    res=json.loads((tmp/'result.json').read_text())
    if res.get('video'):res['video']['file']=str(vfinal)
    (tmp/'result.json').write_text(json.dumps(res,indent=2,ensure_ascii=False)+'\n')
    if final.exists():shutil.rmtree(final)     # only possible if a previous rename was interrupted without result.json
    tmp.rename(final)
    return {'trial':str(rel),'skipped':False,'success':r['success'],'failure_reason':r['failure_reason'],
            'gpt_calls':(r.get('gpt') or {}).get('calls')}

def excerpt(trial_dir,out_md):
    """E8: readable excerpt of a real GPT tool-call record (gpt_trace.json of one trial)."""
    d=Path(trial_dir);tr=json.loads((d/'gpt_trace.json').read_text());res=json.loads((d/'result.json').read_text())
    skills={(round(e['sim_time_start'],2),e['skill']):e for e in res['skills']}
    L=[f"# GPT 工具调用记录节选 — {res['suite']} / {res['scenario_kind']} / seed {res['seed']}",'',
       f"- 指令（goal，原文）：{tr['goal']}",f"- 模型：{tr['model']}；instructions sha256 `{tr['instructions_sha256'][:12]}…`",
       f"- 结果（统一评估器）：success={res['success']}，failure_reason={res['failure_reason']}，有效块 {res['eval']['valid_pieces']}/{res['eval']['target_pieces']}，"
       f"额外肉条 {res['eval']['extra_strips']}",
       f"- GPT 调用 {res['gpt']['calls']} 次，总延迟 {res['gpt']['latency_s_total']:.1f} s（占任务时间 {100*(res['gpt'].get('latency_frac_of_task') or 0):.0f} %），"
       f"token 入/出 {res['gpt']['input_tokens']}/{res['gpt']['output_tokens']}，"+(f"估算费用 ${res['gpt']['cost_usd_est']:.3f}" if res['gpt'].get('cost_usd_est') is not None else '费用未估算（无核实价格）')+f"，非法选择 {res['gpt']['illegal_choices']}",
       f"- 源文件：`{d}/gpt_trace.json`（未改动；本表只做排版）",'',
       '| # | 仿真时间 s | 状态 | 技能 (cut_position) | 理由（模型原话） | 延迟 s | 执行结果 |','|---|---|---|---|---|---|---|']
    k=0
    for c in tr['calls']:
        if c['kind']!='decision':
            L.append(f"|  | {c.get('sim_time')} | | API 错误 {c.get('error_type')} | | {c.get('latency_s',0):.2f} | 重试 |");continue
        k+=1;cp='' if c.get('cut_position') is None else f" ({c['cut_position']:.3f})"
        e=skills.get((round(c['sim_time'] or 0,2),c['skill']))
        outcome='**被拒绝**：'+c['rejection'][:80] if c['illegal'] else (f"{e['status']}：{e['detail'][:90]}" if e else '')
        L.append(f"| {k} | {c['sim_time']:.2f} | {c['state']} | {c['skill']}{cp} | {(c.get('reason') or '').replace('|','/')} | {c['latency_s']:.2f} | {outcome.replace('|','/')} |")
    Path(out_md).write_text('\n'.join(L)+'\n');print('wrote',out_md)

def main():
    if len(sys.argv)==4 and sys.argv[1]=='--excerpt':excerpt(sys.argv[2],sys.argv[3]);return
    a=argparse.ArgumentParser();a.add_argument('--suite',choices=['S1','S2','S3'],required=True)
    a.add_argument('--method',choices=['SM','AG'],required=True);a.add_argument('--kinds',nargs='*')
    a.add_argument('--round',type=int,default=1,help='test round k (PREREGISTRATION §1b)')
    a.add_argument('--workers',type=int,default=4);a.add_argument('--out-root',default=None,help='default: evidence/v3/formal (round 1), evidence/v4/formal (round 2)')
    a.add_argument('--list',action='store_true',help='print the trial list and exit (no simulation)');a=a.parse_args()
    from dualcut.v3.rounds import info,excluded
    R=info(a.round);T=trials(a.suite,a.method,a.kinds,a.round)
    if a.out_root is None:a.out_root=str(REPO/R['formal'])
    videos=VIDEOS if a.round==1 else R['videos']
    EX=excluded(REPO,a.round)
    for t in [t for t in T if (t['suite'],t['kind'],t['seed']) in EX]:
        print(f"skip {t['suite']}/{t['kind']}/{t['seed']}: scene not buildable (round {a.round} scene-build check; excluded for every method)",flush=True)
    T=[t for t in T if (t['suite'],t['kind'],t['seed']) not in EX]
    if a.list:
        for t in T:print(t['suite'],t['kind'],t['seed'],'round',t['round'])
        print(len(T),'trials');return
    if a.method=='AG':
        m=os.environ.get('OPENAI_MODEL') or FORMAL_MODEL
        if m!=FORMAL_MODEL:sys.exit(f'REFUSED: formal AG model must be {FORMAL_MODEL} (OPENAI_MODEL={m})')
        os.environ['OPENAI_MODEL']=FORMAL_MODEL
    commit=preflight(round_k=a.round);out_root=Path(a.out_root);out_root.mkdir(parents=True,exist_ok=True)
    if a.workers>12:sys.exit('cut_w1 limit: <= 12 simulation processes')
    print(f'{time.strftime("%F %T")} {a.suite}/{a.method}: {len(T)} trials, commit {commit}, out {out_root}',flush=True)
    stop=False
    with ProcessPoolExecutor(a.workers) as ex:
        futs={ex.submit(run_trial,t,a.method,out_root,videos):t for t in T}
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
