"""Agent-side freeze validation (v4_w5 BRIEF 3.1; adoption rule preregistered in PREREGISTRATION_r2).

Real GPT (gpt-6-astra), code = clean worktree at tag v4-prereg-r2 (PYTHONPATH=<that worktree>/src), AG_PROMPT_VARIANT=r2,
3 development-seed episodes: S3 I1 (seed 48590), S3 I3 (48591), S2 push_occlusion_sync (48592).
Rule: >= 2 of 3 succeed AND 0 illegal choices AND 0 API errors -> round-2 AG uses the r2 variant; otherwise v3 (switch off).
"API errors" = every failed request attempt in the 3 episodes (summary api_errors, retried ones included; strict reading).
Exception (DECISION v4_w5, flagged to the boss): an episode whose API error is HTTP 429 insufficient_quota/
credit_balance_exhausted (confirmed by a probe right after) means the credit is not available, not an agent property:
the attempt is VOID (episode dirs moved to ag_freeze_void/<time>/, kept) and the validation is repeated when the credit
is back (exit 75).
Idempotent: an episode with result.json is reused; a leftover .tmp is deleted and rerun.
Writes <AG_EVID>/AG_FREEZE.md + AG_FREEZE.json (decision, per-episode result, calls) once all 3 episodes exist.
Exit: 0 decision written | 75 quota (void) | 3 budget exhausted | 1 error.
"""
import hashlib,json,os,shutil,subprocess,sys,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
CC=Path.home()/'Documents/chicken_cutting'
EVID=Path(os.environ.get('AG_EVID',CC/'dual_franka_cutting/evidence/v4'))
DATA=Path(os.environ.get('AG_DATA',CC/'data_v4'))
OUT=EVID/'dev/v4_w5/ag_freeze';VID=DATA/'dev_videos/ag_freeze'
AG=Path(__file__).resolve().parent

def episodes():
    from dualcut.v3.scenarios import S3_ORDER,S3_INSTRUCTIONS,s3_overrides,s2_overrides
    from dualcut.v3.agentic import GOAL_HALVES
    i1,i3=S3_ORDER[0],S3_ORDER[2]
    return [{'suite':'S3','kind':i1,'seed':48590,'instruction_id':i1,'goal':S3_INSTRUCTIONS[i1],'overrides':s3_overrides(i1,48590)},
            {'suite':'S3','kind':i3,'seed':48591,'instruction_id':i3,'goal':S3_INSTRUCTIONS[i3],'overrides':s3_overrides(i3,48591)},
            {'suite':'S2','kind':'push_occlusion_sync','seed':48592,'instruction_id':'halves','goal':GOAL_HALVES,
             'overrides':s2_overrides('push_occlusion_sync',48592)}]

def run_ep(e):
    from dualcut.v3.skill_episode import run_skill_episode
    rel=Path(e['suite'])/e['kind']/f"seed_{e['seed']}";final=OUT/rel;tmp=final.with_name(final.name+'.tmp')
    if (final/'result.json').exists():return str(rel)
    if tmp.exists():shutil.rmtree(tmp)
    import contextlib,io
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        run_skill_episode(e['overrides'],tmp,planner='gpt',suite=f"{e['suite']}_freeze",scenario_kind=e['kind'],
                          instruction_id=e['instruction_id'],goal=e['goal'],video=True,gpt_tag=f'formal_r2_validate/{rel}',
                          posthoc=False,video_path=VID/rel/'overview.mp4',ts_gzip=True,extra={'trial_path':str(rel),'purpose':'AG agent-side freeze validation'})
    (tmp/'console.txt').write_text(buf.getvalue())
    if final.exists():shutil.rmtree(final)
    tmp.rename(final);return str(rel)

def quota_suspect(res,d):
    if res.get('failure_reason')!='API_ERROR':return False
    try:tr=json.loads((d/'gpt_trace.json').read_text())
    except Exception:return True
    return any(c.get('kind')=='api_error' and c.get('status_code')==429 for c in tr['calls'])

def probe():
    r=subprocess.run([sys.executable,str(AG/'probe.py')],capture_output=True,text=True).stdout.strip() or 'ERR NoOutput'
    with open(DATA/'credit_probe.log','a') as f:f.write(f"{time.strftime('%F %T')} {r} (freeze validation)\n")
    return r

def main():
    import dualcut.v3.agentic as A
    if os.environ.get('AG_PROMPT_VARIANT')!='r2':sys.exit('REFUSED: run with AG_PROMPT_VARIANT=r2')
    if os.environ.get('OPENAI_MODEL')!='gpt-6-astra':sys.exit('REFUSED: OPENAI_MODEL must be gpt-6-astra')
    E=episodes();OUT.mkdir(parents=True,exist_ok=True)
    code=Path(A.__file__).resolve().parents[3];commit=subprocess.run(['git','rev-parse','HEAD'],cwd=code,capture_output=True,text=True).stdout.strip()
    dirty=subprocess.run(['git','status','--porcelain','--untracked-files=no'],cwd=code,capture_output=True,text=True).stdout.strip()
    if 'r2' not in getattr(A,'PROMPT_VARIANTS',()):
        write({'decision':'v3','why':f'the frozen code ({commit}) has no r2 prompt variant (dualcut.v3.agentic.PROMPT_VARIANTS missing): nothing to validate','episodes':[],'commit':commit})
        return 0
    if dirty:sys.exit(f'REFUSED: code tree {code} is dirty')
    with ProcessPoolExecutor(3) as ex:list(ex.map(run_ep,E))
    rows=[];void=False
    for e in E:
        d=OUT/e['suite']/e['kind']/f"seed_{e['seed']}";r=json.loads((d/'result.json').read_text());g=r.get('gpt') or {}
        if r.get('failure_reason')=='BUDGET_EXHAUSTED':print('BUDGET_EXHAUSTED during validation');return 3
        if quota_suspect(r,d):
            p=probe();print('API_ERROR with HTTP 429 in',d,'-> probe:',p)
            if p.startswith('429 insufficient_quota') or p.startswith('429 credit_balance_exhausted'):void=True
        rows.append({'episode':f"{e['suite']}/{e['kind']}/seed_{e['seed']}",'success':bool(r['success']),'failure_reason':r['failure_reason'],
                     'calls':g.get('calls'),'illegal_choices':g.get('illegal_choices'),'api_errors':g.get('api_errors'),
                     'prompt_variant':g.get('prompt_variant'),'git_commit':r.get('git_commit'),'cost_usd_est':g.get('cost_usd_est'),
                     'eval_valid_pieces':(r.get('eval') or {}).get('valid_pieces'),'eval_target_pieces':(r.get('eval') or {}).get('target_pieces')})
    if void:
        dst=EVID/'dev/v4_w5/ag_freeze_void'/time.strftime('%Y%m%d_%H%M%S');dst.mkdir(parents=True)
        for s in ('S2','S3'):
            if (OUT/s).exists():shutil.move(str(OUT/s),str(dst/s))
        (dst/'README.md').write_text('VOID freeze-validation attempt: OpenAI credit ran out during it (HTTP 429 insufficient_quota / '
                                     'credit_balance_exhausted confirmed by a probe). Kept, not used for the decision; repeated when credit returns.\n'
                                     +json.dumps(rows,indent=1)+'\n')
        print('VOID (quota); moved to',dst);return 75
    ok=sum(r['success'] for r in rows);ill=sum(r['illegal_choices'] or 0 for r in rows);api=sum(r['api_errors'] or 0 for r in rows)
    adopt=ok>=2 and ill==0 and api==0
    write({'decision':'r2' if adopt else 'v3','why':f'{ok}/3 succeeded, {ill} illegal choices, {api} API errors -> '+('r2 adopted' if adopt else 'rule not met: v3 prompt (switch off)'),
           'episodes':rows,'commit':commit,'successes':ok,'illegal_choices':ill,'api_errors':api})
    return 0

def write(d):
    d['time']=time.strftime('%F %T');d['rule']='>= 2 of 3 succeed AND 0 illegal choices AND 0 API errors -> r2; else v3 (AG_PROMPT_VARIANT off)'
    d['validator_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    (EVID/'AG_FREEZE.json').write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n')
    L=['# AG agent-side freeze (round 2)','',f"- time: {d['time']}",f"- code: `{d['commit']}` (tag v4-prereg-r2 worktree), model gpt-6-astra, AG_PROMPT_VARIANT=r2",
       f"- rule (preregistered): {d['rule']}",f"- **decision: round-2 AG uses `{d['decision']}`** — {d['why']}",
       f"- validator: `v4_ag/validate_r2.py` sha256 `{d['validator_sha256'][:16]}…`; episodes in `evidence/v4/dev/v4_w5/ag_freeze/` (development seeds 48590–48592)",'',
       '| episode | success | failure_reason | pieces | GPT calls | illegal | API errors | cost USD (est.) |','|---|---|---|---|---|---|---|---|']
    for r in d['episodes']:
        c=r.get('cost_usd_est');L.append(f"| {r['episode']} | {r['success']} | {r['failure_reason']} | {r['eval_valid_pieces']}/{r['eval_target_pieces']} | {r['calls']} | {r['illegal_choices']} | {r['api_errors']} | {'' if c is None else f'{c:.3f}'} |")
    (EVID/'AG_FREEZE.md').write_text('\n'.join(L)+'\n');print('\n'.join(L))

if __name__=='__main__':sys.exit(main())
