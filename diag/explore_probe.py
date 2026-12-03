import sys,json,numpy as np
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor
from dualcut.vision import observe
over=json.loads(sys.argv[1]);force=float(sys.argv[2]);dist=float(sys.argv[3])
cfg=Config.load(**over);sim=Simulation(cfg);e=SkillExecutor(sim,'rgbd','force')
for sk in ['observe','stabilize','align','cut','retract']:r=e.execute(sk)
truth=sim.tissue.broken_fraction
o0=observe(sim,'rgbd');p0,_=sim.left.pose();e.hold.target=force
for _ in range(100):e.tick('probe')
ref=e.hold_ref.copy();n=int(1.5/e.dt)
for j in range(n):e.hold_ref[1]=ref[1]-dist*min(1,(j+1)/(n*.7));e.tick('probe')
for _ in range(30):e.tick('probe')
o1=observe(sim,'rgbd');p1,_=sim.left.pose()
dm=np.array(o1.center)-np.array(o0.center);dp=(p1-p0)[:2]
print(json.dumps({'over':over,'F':force,'dist':dist,'truth_broken':truth,'pad_dy_mm':round(1000*dp[1],2),'marker_dy_mm':round(1000*dm[1],2),'ratio':round(dm[1]/dp[1],3),'hold_fz':round(float(sim.contact_force(sim.left,False)[2]),2)}))
