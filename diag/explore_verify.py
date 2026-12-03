import sys,json,numpy as np
from pathlib import Path
from PIL import Image
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor
from dualcut.vision import unproject
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True);over=json.loads(sys.argv[2]) if len(sys.argv)>2 else {}
cfg=Config.load(**over);sim=Simulation(cfg);e=SkillExecutor(sim,'rgbd','force')
for sk in ['observe','stabilize','align','cut','retract']:
    r=e.execute(sk);print(sk,r.status,r.detail,flush=True)
print('truth broken',sim.tissue.broken_fraction)
def snap(tag):
    rgb=sim.render('top');depth=sim.render('top',True);Image.fromarray(rgb).save(out/f'{tag}_rgb.png')
    cam=sim.model.camera('top').id;h,w=depth.shape;vv,uu=np.mgrid[0:h,0:w]
    pts=unproject(np.c_[uu.ravel(),vv.ravel()],depth,sim.model.cam_fovy[cam],sim.data.cam_xpos[cam],sim.data.cam_xmat[cam]).reshape(h,w,3)
    np.savez_compressed(out/f'{tag}.npz',rgb=rgb,depth=depth,pts=pts)
    o=e.observation;c=cfg
    # height profile across the seam
    sel=(np.abs(pts[...,0]-o.center[0])<.05)&(np.abs(pts[...,1]-o.center[1])<.03)&(pts[...,2]>c.table_z-.01)
    P=pts[sel];bins=np.linspace(-.03,.03,31);idx=np.digitize(P[:,1]-o.center[1],bins)
    prof=[float(np.median(P[idx==i,2])) if np.any(idx==i) else None for i in range(1,len(bins))]
    print(tag,'profile z(mm) across seam:',[None if v is None else round(1000*(v-c.table_z),1) for v in prof])
snap('after_retract')
# light drag probe: increase hold, move pad -y
p,_=sim.left.pose();e.hold.target=float(sys.argv[3]) if len(sys.argv)>3 else 4.0
for _ in range(100):e.tick('probe')
ref=e.hold_ref.copy()
for j in range(150):
    e.hold_ref[1]=ref[1]-.008*min(1,(j+1)/100);e.tick('probe')
p2,_=sim.left.pose();print('pad moved',(p2-p).round(4),'hold fz',sim.contact_force(sim.left,False).round(2))
pn,_=sim.nodes();t=sim.tissue;side=np.array([k[0] for k in sorted(t.index,key=t.index.get)])
print('side0 mean y',pn[side==0,1].mean().round(4),'side1 mean y',pn[side==1,1].mean().round(4),'inner gap', (pn[t.seams[:,1],1]-pn[t.seams[:,0],1]).mean().round(4))
snap('after_probe')
