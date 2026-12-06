import sys,os,hashlib,json;os.environ.setdefault('MUJOCO_GL','egl')
sys.path.insert(0,'/home/steven/Documents/chicken_cutting/dual_franka_cutting/src')
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor
from dualcut.agent import RulePlanner
from dualcut.v3.scenarios import train_overrides
from dualcut.v3 import posthoc
seed=int(sys.argv[1]);use=sys.argv[2]=='pre'
cfg=Config.load(**train_overrides(seed));sim=Simulation(cfg)
if use:posthoc.capture_pre(sim)
ex=SkillExecutor(sim,'rgbd','force');pl=RulePlanner(cfg.max_recoveries)
for _ in range(cfg.max_agent_steps):
    r=ex.execute(pl.choose(ex.snapshot()))
    if ex.state in ('COMPLETE','ABORTED'):break
h=hashlib.sha256(json.dumps(sim.rows,default=float).encode()).hexdigest()[:12]
print(seed,'pre' if use else 'nopre',ex.state,h,int((sim.tissue.damage>=1).sum()),round(sim.data.time,2))
