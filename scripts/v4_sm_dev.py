"""v4 development SM episodes (RulePlanner, rgbd, force) with config-override
variants, for before/after comparisons on development seeds only.

  PYTHONPATH=src .venv/bin/python scripts/v4_sm_dev.py --cases cases.json --out <dir> --workers 7
cases.json: [{"kind": "normal"|<S2 kind>|<S3 instruction>, "seed": int, "variant": name, "overrides": {...}}]
Resumable: a case with result.json is skipped. No video, no posthoc.
Output <out>/<variant>/<kind>/seed_<seed>/result.json (+console.txt); summary via --summary.
"""
import argparse,contextlib,io,json,os,shutil,sys,time,collections
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')

def allowed_seed(s):return 47000<=s<=47399 or 49500<=s<=49599 or 47400<=s<=47799 or 48000<=s<=48399

def run_case(c,out):
    from dualcut.v3.skill_episode import run_skill_episode
    from dualcut.v3.scenarios import train_overrides,s2_overrides,s3_overrides,S3_INSTRUCTIONS
    from dualcut.v3.agentic import GOAL_HALVES
    kind,seed=c['kind'],int(c['seed'])
    if not allowed_seed(seed):raise ValueError('not a v4 development seed')
    d=Path(out)/c['variant']/kind/f'seed_{seed}'
    if (d/'result.json').exists():return {'case':str(d),'skipped':True}
    tmp=d.with_name(d.name+'.tmp')
    if tmp.exists():shutil.rmtree(tmp)
    if kind=='normal':ov=train_overrides(seed);goal=GOAL_HALVES;instr='halves'
    elif kind in S3_INSTRUCTIONS:ov=s3_overrides(kind,seed);goal=S3_INSTRUCTIONS[kind];instr=kind
    else:ov=s2_overrides(kind,seed);goal=GOAL_HALVES;instr='halves'
    ov={**ov,**c.get('overrides',{})}
    planner='rule'
    if c.get('script'):
        # dev-only fixed skill sequence (library mechanics check, NOT a method; as scripts/v3_calib_dev_episode.py)
        from dualcut.v3 import skill_episode as se
        seq=[tuple(x) for x in c['script']]
        class ScriptPlanner(se.GPTPlannerV3):
            provider='script'
            def __init__(self,goal,tag=''):self.seq=list(seq);self.last_choice=None;self.trace=[];self.model='script(dev-only)'
            def choose(self,snap,sim_time=None,last_result=None):
                sk,cp=self.seq.pop(0) if self.seq else ('abort',None)
                if sk not in snap['allowed_skills']:sk,cp='abort',None
                self.last_choice={'skill':sk,'cut_position':cp}
                self.trace.append({'kind':'decision','sim_time':sim_time,'state':snap['state'],'skill':sk,'cut_position':cp,'reason':'dev script','response_id':None})
                return sk
            def summary(self,task_seconds_sim=None):return {'calls':0,'latency_s_total':0.,'model':self.model,'note':'dev script, not a method'}
        se.GPTPlannerV3=ScriptPlanner;planner='gpt';run_skill_episode=se.run_skill_episode
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf):
        r=run_skill_episode(ov,tmp,planner=planner,suite='v4dev',scenario_kind=kind,instruction_id=instr,goal=goal,video=False,
                            extra={'v4_variant':c['variant']})
    (tmp/'console.txt').write_text(buf.getvalue())
    if d.exists():shutil.rmtree(d)
    tmp.rename(d)
    return {'case':str(d),'success':r['success'],'failure_reason':r['failure_reason']}

def summary(out):
    rows=collections.defaultdict(list)
    for f in Path(out).glob('*/*/seed_*/result.json'):
        r=json.load(open(f));v=f.parts[-4];k=f.parts[-3]
        vl=r.get('verify_log') or []
        rows[(v,k)].append({'seed':r['seed'],'success':r['success'],'fail':r['failure_reason'],'n_verify':len(vl),
                            'n_cuts':sum(1 for e in r['skills'] if e['skill']=='cut'),
                            'fn':sum(1 for x in vl if x['graph_truth_separated'] and not x['decision']),
                            'fp':sum(1 for x in vl if not x['graph_truth_separated'] and x['decision']),
                            'err_mm':None if not r['eval'].get('cuts') or r['eval']['cuts'][0]['error_m'] is None else 1000*r['eval']['cuts'][0]['error_m'],
                            'sim_s':r['sim_seconds']})
    return rows

def main():
    a=argparse.ArgumentParser();a.add_argument('--cases');a.add_argument('--out',required=True);a.add_argument('--workers',type=int,default=7)
    a.add_argument('--summary',action='store_true');a=a.parse_args()
    if a.summary:
        rows=summary(a.out);print('| variant | kind | N | success | RELEASED_UNVERIFIED | other fails | mean cuts | probe FN | probe FP | per-seed |')
        print('|---|---|---|---|---|---|---|---|---|---|')
        for (v,k),R in sorted(rows.items(),key=lambda x:(x[0][1],x[0][0])):
            R.sort(key=lambda x:x['seed'])
            print(f"| {v} | {k} | {len(R)} | {sum(x['success'] for x in R)} | {sum(x['fail']=='RELEASED_UNVERIFIED' for x in R)} | "
                  f"{collections.Counter(x['fail'] for x in R if x['fail'] and x['fail']!='RELEASED_UNVERIFIED')} | {sum(x['n_cuts'] for x in R)/len(R):.2f} | "
                  f"{sum(x['fn'] for x in R)} | {sum(x['fp'] for x in R)} | "+' '.join(f"{x['seed']}:{'S' if x['success'] else (x['fail'] or '?')[:8]}" for x in R)+' |')
        json.dump({f'{v}/{k}':R for (v,k),R in rows.items()},open(Path(a.out)/'summary.json','w'),indent=1);return
    assert a.workers<=7
    C=json.load(open(a.cases));print(time.strftime('%F %T'),len(C),'cases',flush=True)
    with ProcessPoolExecutor(a.workers) as ex:
        futs={ex.submit(run_case,c,a.out):c for c in C}
        for f in as_completed(futs):
            try:print(time.strftime('%F %T'),json.dumps(f.result()),flush=True)
            except Exception as e:print(time.strftime('%F %T'),'ERROR',futs[f],type(e).__name__,e,flush=True)

if __name__=='__main__':main()
