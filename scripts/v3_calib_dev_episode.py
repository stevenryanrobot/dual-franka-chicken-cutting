"""Development episodes (development seeds 40000-49999 only; never formal seeds).

  --method SM      RulePlanner (unchanged)
  --method AG      GPTPlannerV3 (real API; counts against the ledger)
  --method script  fixed skill/parameter sequence (library mechanics check only;
                   NOT a method and never reported as one)

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_calib_dev_episode.py \
      --suite S3 --task I1_three_pieces --method AG --seed 40300 [--video]
Output: ~/Documents/chicken_cutting/data_v3/dev/<suite>_<task>_<method>_seed<seed>/ (+ a copy of
result.json / gpt_trace.json under evidence/v3/dev/ for the record).
"""
import argparse,json,os,shutil,sys
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
from dualcut.v3.scenarios import train_overrides,s2_overrides,s3_overrides,S3_INSTRUCTIONS
from dualcut.v3.agentic import GOAL_HALVES
from dualcut.v3 import skill_episode

ROOT=Path(__file__).resolve().parents[1];DATA=Path.home()/'Documents/chicken_cutting/data_v3/dev'
SCRIPTS={'I1_three_pieces':[('observe',None),('stabilize',None),('align',1/3),('cut',None),('retract',None),('verify',None),
                            ('observe',None),('stabilize',None),('align',2/3),('cut',None),('retract',None),('verify',None),('release',None)],
         'I2_cut_at_third':[('observe',None),('stabilize',None),('align',1/3),('cut',None),('retract',None),('verify',None),('release',None)],
         'I3_trim_tip_then_halve':[('observe',None),('stabilize',None),('align',.8),('cut',None),('retract',None),('verify',None),
                                   ('observe',None),('stabilize',None),('align',None),('cut',None),('retract',None),('verify',None),('release',None)]}

from dualcut.v3.agentic import GPTPlannerV3
SEQ=[]
class ScriptPlanner(GPTPlannerV3):
    """Dev-only: replays the fixed sequence SEQ; aborts when a step is not allowed."""
    provider='script'
    def __init__(self,goal,tag=''):
        self.seq=list(SEQ);self.last_choice=None;self.trace=[];self.model='script(dev-only)'
    def choose(self,snap,sim_time=None,last_result=None):
        sk,cp=self.seq.pop(0) if self.seq else ('abort',None)
        if sk not in snap['allowed_skills']:sk,cp='abort',None
        self.last_choice={'skill':sk,'cut_position':cp}
        self.trace.append({'kind':'decision','sim_time':sim_time,'state':snap['state'],'skill':sk,'cut_position':cp,'reason':'dev script','response_id':None})
        return sk
    def summary(self,task_seconds_sim=None):return {'calls':0,'latency_s_total':0.,'model':self.model,'note':'dev script, not a method'}

def main():
    a=argparse.ArgumentParser();a.add_argument('--suite',choices=['S1','S2','S3'],required=True);a.add_argument('--task',required=True)
    a.add_argument('--method',choices=['SM','AG','script'],required=True);a.add_argument('--seed',type=int,required=True)
    a.add_argument('--video',action='store_true');a.add_argument('--tag',default='');a=a.parse_args()
    if not 40000<=a.seed<=49999:sys.exit('development seeds only (40000-49999)')
    if a.suite=='S3':ov=s3_overrides(a.task,a.seed);goal=S3_INSTRUCTIONS[a.task];instr=a.task;kind=a.task
    elif a.suite=='S2':ov=s2_overrides(a.task,a.seed);goal=GOAL_HALVES;instr='halves';kind=a.task
    else:ov=train_overrides(a.seed);goal=GOAL_HALVES;instr='halves';kind='normal'
    name=f'{a.suite}_{a.task}_{a.method}_seed{a.seed}{a.tag}';out=DATA/name
    if (out/'result.json').exists():sys.exit(f'{out} exists')
    if a.method=='script':
        SEQ[:]=SCRIPTS[a.task];skill_episode.GPTPlannerV3=ScriptPlanner   # dev only: drives the 'gpt' code path (parameter passing)
        planner='gpt'
    else:planner={'SM':'rule','AG':'gpt'}[a.method]
    r=skill_episode.run_skill_episode(ov,out,planner=planner,suite=f'dev_{a.suite}',scenario_kind=kind,instruction_id=instr,
                                      goal=goal,video=a.video,gpt_tag=f'dev/{name}')
    ev=ROOT/'evidence/v3/dev'/name;ev.mkdir(parents=True,exist_ok=True)
    for f in ('result.json','gpt_trace.json','console.txt'):
        if (out/f).exists():shutil.copy(out/f,ev/f)
    keys=('method','success','failure_reason','sim_seconds','wall_seconds','recoveries','cuts_started')
    print(json.dumps({k:r.get(k) for k in keys}|{'eval':{k:r['eval'][k] for k in ('valid_pieces','extra_strips','mass_fractions','cuts')}}
                     |({'gpt':{k:r['gpt'].get(k) for k in ('calls','illegal_choices','cost_usd_est')}} if 'gpt' in r and isinstance(r['gpt'],dict) else {}),
                     indent=1,ensure_ascii=False,default=str))

if __name__=='__main__':main()
