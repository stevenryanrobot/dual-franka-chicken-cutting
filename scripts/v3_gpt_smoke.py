"""One real GPT decision on a fixed READY snapshot + one illegal-choice round trip
check is NOT forced (the model decides). Writes evidence/v3/gpt_smoke/trace.json.
  source ~/.config/openai.env; export OPENAI_MODEL=gpt-6.2-sol; .venv/bin/python scripts/v3_gpt_smoke.py"""
import json,time
from pathlib import Path
from dualcut.v3.agentic import GPTPlannerV3,GOAL_HALVES
out=Path(__file__).resolve().parents[1]/'evidence/v3/gpt_smoke';out.mkdir(parents=True,exist_ok=True)
snap={'state':'READY','allowed_skills':['abort','observe'],'fault':None,'observation':None,'force_z_N':0.0,
      'hold_force_z_N':0.0,'recent_results':[],'verification_mode':'vision_probe'}
p=GPTPlannerV3(GOAL_HALVES,tag='smoke/protocol')
choice=p.choose(snap,sim_time=0.4)
snap2={**snap,'state':'OBSERVED','allowed_skills':['abort','observe','stabilize'],
       'observation':{'center':[0.5,0.0],'surface_z':0.43,'direction':[0.0,1.0],'confidence':1.0,'mode':'rgbd','timestamp':0.4,'support_offset':0.027,'support_z':None}}
choice2=p.choose(snap2,sim_time=0.4,last_result={'skill':choice,'status':'OK','detail':'localized using rgbd','sim_time':0.4,'state':'OBSERVED'})
res={'time':time.strftime('%Y-%m-%dT%H:%M:%S'),'choices':[choice,choice2],'trace':p.trace,'summary':p.summary()}
(out/'trace.json').write_text(json.dumps(res,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(res,indent=1,ensure_ascii=False))
