"""v4_w2 development episodes (v4_w2 seeds 48000-48399 only; never formal seeds).

Scripted skill sequences (library mechanics check; NOT a method, never reported as one) through the
GPTPlannerV3 code path, as scripts/v3_calib_dev_episode.py, with:
  --no-clear-view   SkillExecutor.CLEAR_VIEW=False (the v3 behaviour, for before/after on the same code)
  --i3-second {default,param}  I3 second cut: align(null) (default line) or align(<half of the rest>)
Output: ~/Documents/chicken_cutting/data_v4/dev/v4_w2/<name>/ (+ result.json copy in evidence/v4/dev/v4_w2/).
"""
import argparse,json,os,shutil,sys
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
from dualcut.v3.scenarios import s3_overrides,S3_INSTRUCTIONS
from dualcut.v3 import skill_episode
from dualcut.v3.evaluator import TASKS
from dualcut import skills

ROOT=Path(__file__).resolve().parents[2];DATA=Path.home()/'Documents/chicken_cutting/data_v4/dev/v4_w2'
def seq(task,i3_second):
    O=[('observe',None),('stabilize',None)];C=[('cut',None),('retract',None),('verify',None)]
    cuts=TASKS[task]['cuts']
    if task=='I3_trim_tip_then_halve':
        tip=cuts[0];second=None if i3_second=='default' else (tip/2 if cuts[1] is None else cuts[1])
        lines=[tip,second]
    else:lines=list(cuts)
    s=[]
    for f in lines:s+=O+[('align',f)]+C
    return s+[('release',None)]

from dualcut.v3.agentic import GPTPlannerV3
SEQ=[]
class ScriptPlanner(GPTPlannerV3):
    """Dev-only: replays the fixed sequence SEQ; one recover is allowed after a recoverable fault (then the
    failed align/cut is repeated, as the round-1 AG did); aborts when a step is not allowed."""
    provider='script'
    def __init__(self,goal,tag=''):
        self.seq=list(SEQ);self.last_choice=None;self.trace=[];self.model='script(dev-only)';self.last=(None,None);self.last_align=('align',None);self.passes=0
    def choose(self,snap,sim_time=None,last_result=None):
        if snap['state']=='PAUSED' and 'recover' in snap['allowed_skills']:
            sk,cp='recover',None
            if self.last[0]=='cut':self.seq[:0]=[self.last_align,('cut',None)]
            elif self.last[0]=='align':self.seq[:0]=[self.last_align]
        else:
            lr=last_result or {}
            if lr.get('skill')=='verify' and lr.get('status')=='OK' and 'NOT separated' in (lr.get('detail') or '') and self.passes<2:
                # as the round-1 AG / prompt: after NOT separated, up to two extra passes on the same line
                self.passes+=1;self.seq=[('observe',None),('stabilize',None),self.last_align,('cut',None),('retract',None),('verify',None)]+self.seq   # next-cut steps stay queued after the re-cut
            elif lr.get('skill')=='verify' and 'NOT separated' not in (lr.get('detail') or ''):self.passes=0
            sk,cp=self.seq.pop(0) if self.seq else ('abort',None)
            if sk not in snap['allowed_skills']:sk,cp='abort',None
            if sk=='align':self.last_align=(sk,cp)
        self.last=(sk,cp)
        self.last_choice={'skill':sk,'cut_position':cp}
        self.trace.append({'kind':'decision','sim_time':sim_time,'state':snap['state'],'skill':sk,'cut_position':cp,'reason':'dev script','response_id':None})
        return sk
    def summary(self,task_seconds_sim=None):return {'calls':0,'latency_s_total':0.,'model':self.model,'note':'dev script, not a method'}

def main():
    a=argparse.ArgumentParser();a.add_argument('--task',required=True);a.add_argument('--seed',type=int,required=True)
    a.add_argument('--no-clear-view',action='store_true');a.add_argument('--i3-second',default='default',choices=['default','param'])
    a.add_argument('--i3-def',default='v4',choices=['v4','v3']);a.add_argument('--video',action='store_true');a.add_argument('--tag',default='');a=a.parse_args()
    if not 48000<=a.seed<=48399:sys.exit('v4_w2 development seeds only (48000-48399)')
    skills.SkillExecutor.CLEAR_VIEW=not a.no_clear_view
    if a.i3_def=='v3':TASKS['I3_trim_tip_then_halve']={'cuts':[.8,None],'pieces':3,'piece_min':.03}   # v3 definition (before)
    ov=s3_overrides(a.task,a.seed);goal=S3_INSTRUCTIONS[a.task]
    name=f'S3_{a.task}_script_seed{a.seed}{a.tag}';out=DATA/name
    if (out/'result.json').exists():print(f'{out} exists');return
    SEQ[:]=seq(a.task,a.i3_second);skill_episode.GPTPlannerV3=ScriptPlanner
    r=skill_episode.run_skill_episode(ov,out,planner='gpt',suite='dev_S3',scenario_kind=a.task,instruction_id=a.task,
                                      goal=goal,video=a.video,gpt_tag=f'dev/v4_w2/{name}')
    r2=json.load(open(out/'result.json'));r2['v4_w2']={'clear_view':not a.no_clear_view,'sequence':SEQ,'i3_second':a.i3_second,'i3_def':a.i3_def,'script_version':2,'clear_view_version':getattr(skills.SkillExecutor,'CLEAR_VIEW_VERSION',1),'pythonpath':os.environ.get('PYTHONPATH'),'W6_VARIANT':os.environ.get('W6_VARIANT',''),'TASK':TASKS[a.task]}
    json.dump(r2,open(out/'result.json','w'),indent=1,default=str)
    ev=ROOT/'evidence/v4/dev/v4_w2/episodes'/name;ev.mkdir(parents=True,exist_ok=True)
    for f in ('result.json','gpt_trace.json','console.txt'):
        if (out/f).exists():shutil.copy(out/f,ev/f)
    print(json.dumps({k:r.get(k) for k in ('success','failure_reason','sim_seconds','wall_seconds','recoveries')}
                     |{'eval':{k:r['eval'][k] for k in ('valid_pieces','extra_strips','mass_fractions','cuts')}},default=str))

if __name__=='__main__':main()
