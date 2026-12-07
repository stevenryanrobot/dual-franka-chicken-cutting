"""v4_w2 A3: mass fraction of the piece beyond an ideal straight cut at fraction f of the rest
long-axis extent (from the left/-y end), over development scenes (scene construction only, no method runs).
Ideal cut = every tissue edge whose endpoints straddle the line is broken; pieces = connected components
weighted by the evaluator's node masses (same as evaluator.evaluate). Also: where local y = 0 (plan centroid,
the I3 v3 second-cut target) lies as a fraction, and the thickness at both ends.
  python scripts/v4/w2_tip_mass_distribution.py 48000 48200 out.json"""
import json,sys,os
os.environ.setdefault('MUJOCO_GL','egl')
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.v3.scenarios import s3_overrides
FR=[.70,.72,.75,.78,.80]
def split(t,lines):
    y=t.local_rest[:,1];a,b=t.edges.T;keep=np.ones(len(a),bool)
    for yl in lines:keep&=~((np.minimum(y[a],y[b])<yl)&(np.maximum(y[a],y[b])>=yl))
    g=coo_matrix((np.ones(keep.sum()),(a[keep],b[keep])),shape=(t.n,t.n));n,lab=connected_components(g,directed=False)
    fr=np.bincount(lab,weights=t.node_mass,minlength=n)/t.mass
    # fraction of mass beyond the last line (the +y tip)
    tipl=lab[np.argmax(y)];return float(fr[tipl]),sorted(fr.tolist(),reverse=True)
out=[]
s0,s1,dst=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
for seed in range(s0,s1):
    ov=s3_overrides('I3_trim_tip_then_halve',seed);sim=Simulation(Config.load(**ov));t=sim.tissue
    y=t.local_rest[:,1];lo,hi=float(y.min()),float(y.max());L=hi-lo;z=t.local_rest[:,2]
    r={'seed':seed,'mesh':ov['fl_mesh'],'scale_y':ov['fl_scale_y'],'L_m':L,'centroid_frac':-lo/L,
       'thick_left_m':float(np.ptp(z[y<lo+.015])),'thick_right_m':float(np.ptp(z[y>hi-.015]))}
    for f in FR:
        r[f'tip_{f}']=split(t,[lo+f*L])[0]
        r[f'tip_{f}_plus8mm']=split(t,[lo+f*L+.008])[0]
        r[f'tip_{f}_minus8mm']=split(t,[lo+f*L-.008])[0]
    out.append(r);print(seed,r['mesh'],round(L,4),round(r['centroid_frac'],3),[round(r[f'tip_{f}'],4) for f in FR],flush=True)
json.dump(out,open(dst,'w'),indent=1)
