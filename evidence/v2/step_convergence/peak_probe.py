import sys,json,numpy as np
from dualcut.config import Config;from dualcut.simulation import Simulation;from dualcut.skills import SkillExecutor;from dualcut.agent import RulePlanner
dt=float(sys.argv[1])
sim=Simulation(Config(dt=dt));ex=SkillExecutor(sim,'oracle','force');pl=RulePlanner(0)
H=[];orig=sim.step;prev=[sim.data.ctrl.copy()]
def st(*a,**k):
    c0=sim.data.ctrl.copy();r=orig(*a,**k);d=sim.data;f=sim.contact_force(sim.right,False)
    du=float(np.abs(c0[sim.right.aidx]-prev[0][sim.right.aidx]).max());prev[0]=c0
    m=sim.model;cons=[]
    for i in range(d.ncon):
        g1,g2=m.geom(d.contact[i].geom1).name,m.geom(d.contact[i].geom2).name
        if 'knife' in g1+g2 or 'blade' in g1+g2:cons.append(g1+'|'+g2)
    H.append((float(d.time),float(np.linalg.norm(f)),f.round(3).tolist(),sim.tissue.last_knife_force.round(3).tolist(),sim.tissue.last_contact_force.round(3).tolist(),du,ex.current_skill,ex.phase,cons[:4]))
    return r
sim.step=st
while ex.state not in ('COMPLETE','ABORTED'):ex.execute(pl.choose(ex.snapshot()))
F=np.array([h[1] for h in H]);i=int(F.argmax())
out={'dt':dt,'peak':float(F.max()),'window':[list(h) for h in H[max(0,i-16):i+16]]}
json.dump(out,open(f'runs/peak_probe_{dt}.json','w'),default=str)
print('peak',F.max(),H[i])
