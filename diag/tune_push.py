import sys,json,numpy as np
sys.path.insert(0,'scripts')
from formal_experiment import perturbation
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor
from dualcut.agent import RulePlanner
from dualcut import vision as V
seed=int(sys.argv[1]);o=perturbation(seed)
if 'dist_push_start' not in o:
    o={k:v for k,v in o.items() if not k.startswith('dist_')};o.update(dist_push_start=14.5,dist_push_duration=.4,dist_push_force=3.5)
cfg=Config.load(seed=seed,max_recoveries=2,**o);sim=Simulation(cfg);e=SkillExecutor(sim,'rgbd','force');pl=RulePlanner(2)
errs=[]
orig=V.estimate_marker
def em(*a,**k):
    try:return orig(*a,**k)
    except Exception as ex:errs.append(str(ex));raise
import dualcut.vision;dualcut.vision.estimate_marker=em
for _ in range(24):
    r=e.execute(pl.choose(e.snapshot()))
    if e.state in('COMPLETE','ABORTED'):break
p,_=sim.nodes();t=sim.tissue
yaw=np.degrees(np.arctan2(*(lambda d:(d[1],d[0]))(np.linalg.svd(((p[t.seams[:,0]]+p[t.seams[:,1]])/2)-((p[t.seams[:,0]]+p[t.seams[:,1]])/2).mean(0))[2][0])))
print(json.dumps({'seed':seed,'state':e.state,'ok':e.state=='COMPLETE' and t.separated,'last':r.detail[:80],'center':p.mean(0)[:2].round(3).tolist(),'yaw_deg':round(float(yaw),1),'obs_errors':sorted(set(errs))}))
