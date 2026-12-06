import sys,os;os.environ.setdefault('MUJOCO_GL','egl')
sys.path.insert(0,'/home/steven/Documents/chicken_cutting/dual_franka_cutting/src')
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor
from dualcut.v3.scenarios import train_overrides
seed=int(sys.argv[1]);sim=Simulation(Config.load(**train_overrides(seed)));ex=SkillExecutor(sim,'rgbd','force')
for s in ['observe','stabilize','align','cut','retract','verify']:
    r=ex.execute(s);print(seed,s,r.status,r.detail[:230],flush=True)
print(seed,'truth',sim.tissue.separated,ex.verify_log[-1].get('segment_kerf_m'))
