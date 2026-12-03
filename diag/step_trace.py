"""Per-physics-step trace of an oracle episode (diagnostic for dt convergence)."""
import sys,json,numpy as np
from pathlib import Path
from dualcut.config import Config
from dualcut import simulation as S
from dualcut.run import episode

dt=float(sys.argv[1]);out=Path(sys.argv[2]);extra=json.loads(sys.argv[3]) if len(sys.argv)>3 else {}
rows=[]
orig=S.Simulation.step
def step(self,extra_force=None):
    orig(self,extra_force)
    if self.force_bias:
        f=self.contact_force(self.right,False);t=self.tissue
        rows.append([self.data.time,*f,*t.last_knife_force,*self.knife_velocity,*self.right.pose()[0],
                     float(np.sum(t.damage>=1)),float(t.damage.sum()),float(self.cut_enabled),*self.contact_force(self.left,False)])
S.Simulation.step=step
cfg=Config.load(dt=dt,**extra)
s=episode(cfg,out,'oracle','force')
a=np.array(rows);np.save(out/'steps.npy',a)
n=np.linalg.norm(a[:,1:4],axis=1);i=int(np.argmax(n))
print(json.dumps({'dt':dt,'success':s['success'],'peak':s['peak_force_norm_N'],'peak_t':a[i,0],'peak_row':a[i].tolist(),
 'cut_window':[a[a[:,15]>0,0].min(),a[a[:,15]>0,0].max()] if (a[:,15]>0).any() else None}))
