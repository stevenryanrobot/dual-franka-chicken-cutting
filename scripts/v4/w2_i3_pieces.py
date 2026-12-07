"""v4_w2 A3: piece masses for the v4 I3 targets (0.75 then 0.375 of the length) with ideal straight cuts at the
targets and at every +-8 mm combination (scene construction only). python scripts/v4/w2_i3_pieces.py S0 S1 OUT"""
import json,sys,itertools,os
os.environ.setdefault('MUJOCO_GL','egl')
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.v3.scenarios import s3_overrides
def pieces(t,lines):
    y=t.local_rest[:,1];a,b=t.edges.T;keep=np.ones(len(a),bool)
    for yl in lines:keep&=~((np.minimum(y[a],y[b])<yl)&(np.maximum(y[a],y[b])>=yl))
    g=coo_matrix((np.ones(keep.sum()),(a[keep],b[keep])),shape=(t.n,t.n));n,lab=connected_components(g,directed=False)
    fr=np.bincount(lab,weights=t.node_mass,minlength=n)/t.mass;return sorted(fr.tolist(),reverse=True)
out=[]
for seed in range(int(sys.argv[1]),int(sys.argv[2])):
    ov=s3_overrides('I3_trim_tip_then_halve',seed);t=Simulation(Config.load(**ov)).tissue
    y=t.local_rest[:,1];lo,hi=float(y.min()),float(y.max());L=hi-lo
    T=[lo+.75*L,lo+.375*L];nom=pieces(t,T)
    worst=min(min(p for p in pieces(t,[T[0]+d0,T[1]+d1]) if p>=.01) for d0,d1 in itertools.product((-.008,0,.008),repeat=2))
    out.append({'seed':seed,'mesh':ov['fl_mesh'],'nominal':nom,'min_piece_any_pm8mm':worst})
    print(seed,ov['fl_mesh'],[round(x,4) for x in nom],round(worst,4),flush=True)
json.dump(out,open(sys.argv[3],'w'),indent=0)
