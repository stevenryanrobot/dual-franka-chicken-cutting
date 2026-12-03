"""Measure the RoboCasa knife_6 visual mesh at scale 0.30 and derive the
tool-frame constants used in src/dualcut/tools.py (knife_model='knife6').

Native mesh frame: tip +Y, edge -X, thickness Z.  Tool frame (contract):
x along the edge toward the tip, y blade normal, z from edge to spine,
origin = middle of the working (flat) edge section.

Usage: .venv/bin/python diag/tools_measure_knife6.py   (prints constants)
"""
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
OBJ=ROOT/'assets/knife6/visual/model_normalized_0.obj'
SCALE=0.30
P=np.array([[0,1,0],[0,0,1],[1,0,0]],float)   # native -> (x_t,y_t,z_t) before tilt

def load_obj(path):
    v=[l.split()[1:4] for l in open(path) if l.startswith('v ')]
    return np.array(v,float)

def ry(b):
    c,s=np.cos(b),np.sin(b);return np.array([[c,0,s],[0,1,0],[-s,0,c]])

def measure(obj=OBJ,scale=SCALE,heel_work=-0.050,tip_work=0.055):
    v=load_obj(obj)*scale
    t=v@P.T                                   # untilted tool coords
    blade=t[(np.abs(t[:,1])<0.0016)&(t[:,0]>-0.0535)]
    def env(pts,lo=True,step=0.0025):
        out=[]
        for a in np.arange(pts[:,0].min(),pts[:,0].max()+step,step):
            s=pts[(pts[:,0]>=a)&(pts[:,0]<a+step)]
            if len(s):k=np.argmin(s[:,2]) if lo else np.argmax(s[:,2]);out.append(s[k,[0,2]])
        return np.array(out)
    e0=env(blade)
    za=np.interp(heel_work,e0[:,0],e0[:,1]);zb=np.interp(tip_work,e0[:,0],e0[:,1])
    beta=np.arctan2(zb-za,tip_work-heel_work)   # tilt about y_t: lowers the tip
    R=ry(beta)
    tt=t@R.T
    bl=tt[(np.abs(tt[:,1])<0.0016)&(t[:,0]>-0.0535)]
    e=env(bl);s=env(bl,lo=False)
    # working section endpoints after tilt
    hw=(R@np.array([heel_work,0,za]))[0];tw=(R@np.array([tip_work,0,zb]))[0]
    x0=0.5*(hw+tw)
    work=e[(e[:,0]>=hw)&(e[:,0]<=tw)]
    z0=work[:,1].min()
    origin=np.array([x0,0.,z0])
    tt=tt-origin;e=e-[x0,z0];s=s-[x0,z0]
    handle=tt[t[:,0]<-0.0586]
    return dict(beta=beta,R=R@P,origin=origin,edge=e,spine=s,handle_lo=handle.min(0),handle_hi=handle.max(0),
                all_lo=tt.min(0),all_hi=tt.max(0),work=(hw-x0,tw-x0),verts=tt)

if __name__=='__main__':
    m=measure()
    np.set_printoptions(precision=5,suppress=True)
    print('beta deg',np.degrees(m['beta']),'origin(untilted->tilted)',m['origin'])
    print('mesh->tool rotation\n',m['R'])
    print('working section',m['work'],'max edge z in working section',
          m['edge'][(m['edge'][:,0]>=m['work'][0])&(m['edge'][:,0]<=m['work'][1]),1].max())
    print('edge min z overall',m['edge'][:,1].min())
    print('heel',m['edge'][0],'tip',m['edge'][-1])
    print('handle box',m['handle_lo'],m['handle_hi'])
    print('overall',m['all_lo'],m['all_hi'])
    e=m['edge'];sp=m['spine']
    print('edge every ~10 mm:');idx=np.unique(np.r_[np.arange(0,len(e),4),len(e)-1]);print(repr(np.round(e[idx],5)))
    print('spine every ~10 mm:');idx=np.unique(np.r_[np.arange(0,len(sp),4),len(sp)-1]);print(repr(np.round(sp[idx],5)))

def emit(m=None,step=0.005):
    """Python constants for tools.py (edge/spine resampled every `step`)."""
    m=m or measure()
    def resample(pl):
        xs=np.r_[np.arange(pl[0,0],pl[-1,0],step),pl[-1,0]]
        return np.c_[xs,np.interp(xs,pl[:,0],pl[:,1])]
    e=resample(m['edge']);s=resample(m['spine'])
    f=lambda a:'('+','.join('(%.5f,%.5f)'%tuple(r) for r in a)+')'
    q=m['R']
    print('K6_MESH_R=',repr(np.round(q,6).tolist()))
    print('K6_MESH_POS=',repr(np.round(-m['origin'],6).tolist()))
    print('K6_EDGE=',f(e));print('K6_SPINE=',f(s))
    v=m['verts'];
    for lo,hi in ((-0.127,-0.085),):
        h=v[(v[:,0]>=lo)&(v[:,0]<=hi)]
        print('handle section',lo,hi,h.min(0),h.max(0))
if __name__=='__main__' and '--emit' in sys.argv:emit()
