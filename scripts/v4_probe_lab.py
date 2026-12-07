"""v4 A1 probe lab (development seeds only): run the SM skill sequence of one
scene up to the first `verify`, snapshot the full state (MuJoCo integration
state + tissue + executor + sim bookkeeping), then run vision_probe variants
from that identical state. Simulator truth is read here ONLY for offline
analysis (labels and diagnostics), never by the probe.

  MUJOCO_GL=egl .venv/bin/python scripts/v4_probe_lab.py --kind normal --seed 47000 \
      --variants v3 drag20 ... --out evidence/v4/dev/v4_w1/lab/<name>.json
Variants are config overrides (VARIANTS below); 'v3' = frozen probe.
"""
import argparse,copy,json,os,sys,time
os.environ.setdefault('MUJOCO_GL','egl')
import numpy as np,mujoco as mj
from scipy.spatial import cKDTree
from dualcut.config import Config
from dualcut.simulation import Simulation,SimulationError
from dualcut.skills import SkillExecutor,seam_frame
from dualcut.vision import ObservationError
from dualcut.agent import RulePlanner
from dualcut.v3.scenarios import train_overrides,s2_overrides

VARIANTS={
 'v3':{'fl_probe_drag':0.},   # explicit: the default became 0.020 (v4 A1)
 'drag15':{'fl_probe_drag':.015},
 'drag20':{'fl_probe_drag':.020},
 'drag25':{'fl_probe_drag':.025},
 'frames5':{'fl_probe_frames':5},
 'unload5':{'fl_probe_frames':5,'fl_probe_unload':.5},
 'regrip28':{'fl_probe_regrip':.028},
 'regrip28_drag20':{'fl_probe_regrip':.028,'fl_probe_drag':.020},
 'drag20_unload5':{'fl_probe_drag':.020,'fl_probe_frames':5,'fl_probe_unload':.5},
 'drag20_frames5':{'fl_probe_drag':.020,'fl_probe_frames':5},
 'hold1':{'fl_probe_hold':1.0},
}
SIM_SKIP=('model','data','tissue','meat','renderer','left','right','cfg')
EX_SKIP=('sim','callback','c')

def snap(sim,ex):
    st=np.empty(mj.mj_stateSize(sim.model,mj.mjtState.mjSTATE_INTEGRATION));mj.mj_getState(sim.model,sim.data,st,mj.mjtState.mjSTATE_INTEGRATION)
    return {'mj':st,'rgba':sim.model.geom_rgba.copy(),'tissue':copy.deepcopy({k:v for k,v in sim.tissue.__dict__.items() if k!='cfg'}),
            'sim':copy.deepcopy({k:v for k,v in sim.__dict__.items() if k not in SIM_SKIP}),
            'ex':copy.deepcopy({k:v for k,v in ex.__dict__.items() if k not in EX_SKIP})}

def restore(sim,ex,S):
    mj.mj_setState(sim.model,sim.data,S['mj'],mj.mjtState.mjSTATE_INTEGRATION);mj.mj_forward(sim.model,sim.data)
    sim.model.geom_rgba[:]=S['rgba']
    sim.tissue.__dict__.update(copy.deepcopy(S['tissue']));sim.__dict__.update(copy.deepcopy(S['sim']))
    ex.__dict__.update(copy.deepcopy(S['ex']))

def truth_diag(sim,ex,p0,p1):
    """Offline: support/free component motion and true min gap per segment."""
    t=sim.tissue;n_,lab,frac=t.components();o=ex.observation;d,n,_=seam_frame(o)
    if o.support_offset<0:n=-n
    c=np.array(o.center);big=[i for i in np.argsort(-frac) if frac[i]>=.02][:2]
    out={'n_components':int(n_),'big_fracs':[float(frac[i]) for i in big],'broken_fraction':float(t.broken_fraction),'separated':bool(t.separated)}
    pad=sim.left.pose()[0][:2]
    if len(big)<2:return out
    A=lab==big[0];B=lab==big[1]
    # support component = the one whose nodes lie on the pad (-n) side
    va=float(np.median((p1[A,:2]-c)@n));vb=float(np.median((p1[B,:2]-c)@n))
    sup,fre=(A,B) if va<vb else (B,A)
    out['support_disp_n_mm']=1000*float(np.mean((p1[sup,:2]-p0[sup,:2])@n));out['free_disp_n_mm']=1000*float(np.mean((p1[fre,:2]-p0[fre,:2])@n))
    near=lambda m:m&(np.abs((p1[:,:2]-c)@n)<.02)
    u=(p1[:,:2]-c)@d;E=np.percentile(u[near(sup|fre)],[0,100/3,200/3,100]);gaps=[]
    for k in range(3):
        sm=near(sup)&(u>=E[k])&(u<=E[k+1]);fm=near(fre)&(u>=E[k])&(u<=E[k+1])
        if sm.sum()<2 or fm.sum()<2:gaps.append(None);continue
        dd,_=cKDTree(p1[fm]).query(p1[sm]);gaps.append(1000*float(dd.min()))
    out['true_min_gap_mm']=gaps
    return out

def main():
    a=argparse.ArgumentParser();a.add_argument('--kind',default='normal');a.add_argument('--seed',type=int,required=True)
    a.add_argument('--variants',nargs='+',default=list(VARIANTS));a.add_argument('--out',required=True)
    a.add_argument('--verify-index',type=int,default=0,help='snapshot before the k-th verify of the SM run (0 = first)')
    a.add_argument('--cut-timeout',type=float,default=None,help='negatives: stop the cut stroke after T s (partial cut)')
    a.add_argument('--bottom-clear',type=float,default=None,help='negatives: cut_bottom_clearance (m), leaves a bottom hinge')
    a=a.parse_args()
    if not (47000<=a.seed<=47399 or 49500<=a.seed<=49599):sys.exit('v4_w1 development seeds only')
    ov=train_overrides(a.seed) if a.kind=='normal' else s2_overrides(a.kind,a.seed)
    if a.cut_timeout is not None:ov['cut_timeout']=a.cut_timeout
    if a.bottom_clear is not None:ov['cut_bottom_clearance']=a.bottom_clear
    base_cfg=Config.load(**ov);sim=Simulation(base_cfg);ex=SkillExecutor(sim,'rgbd','force');pl=RulePlanner(base_cfg.max_recoveries)
    log=[];nver=0;t0=time.time();res={'kind':a.kind,'seed':a.seed,'overrides':ov,'skills':log,'variants':{}}
    for _ in range(base_cfg.max_agent_steps):
        sk=pl.choose(ex.snapshot())
        if sk=='verify':
            if nver==a.verify_index:break
            nver+=1
        r=ex.execute(sk);log.append([sk,r.status,r.detail[:160],round(r.sim_time,2)])
        if ex.state in('COMPLETE','ABORTED'):break
    else:sk=None
    if sk!='verify' or ex.state!='RETRACTED':
        res['no_verify']=True;json.dump(res,open(a.out,'w'),indent=1,default=float);print('no verify reached',log[-3:]);return
    S=snap(sim,ex);res['snap_t']=float(sim.data.time);res['snap_wall_s']=time.time()-t0
    for v in a.variants:
        restore(sim,ex,S);cfg=copy.copy(base_cfg)
        for k,val in VARIANTS[v].items():setattr(cfg,k,val)
        sim.cfg=cfg;ex.c=cfg;p0,_=sim.nodes();tw=time.time();pre={'separated':bool(sim.tissue.separated),'broken_fraction':float(sim.tissue.broken_fraction)}
        try:dec,info=ex.vision_probe();err=None
        except (SimulationError,ObservationError) as e:dec,info,err=None,{},str(e)
        p1,_=sim.nodes()
        res['variants'][v]={'decision':dec,'error':err,'info':info,'truth':truth_diag(sim,ex,p0,p1),'truth_pre':pre,'wall_s':time.time()-tw,'sim_s':float(sim.data.time)-res['snap_t']}
        tr=res['variants'][v]['truth']
        print(f"{a.kind} {a.seed} {v:16s} dec={dec} truth_sep={tr['separated']} bf={tr['broken_fraction']:.2f} "
              f"kerf={[round(1000*x,1) for x in info.get('segment_kerf_m',[])]} follow={info.get('follow_ratio',float('nan')):.3f} "
              f"pad={1000*info.get('pad_dy_m',0):.1f} sup={tr.get('support_disp_n_mm',float('nan')):.1f} free={tr.get('free_disp_n_mm',float('nan')):.1f} "
              f"gap={tr.get('true_min_gap_mm')} err={err}",flush=True)
    sim.cfg=base_cfg
    json.dump(res,open(a.out,'w'),indent=1,default=lambda x:x.tolist() if hasattr(x,'tolist') else float(x))

if __name__=='__main__':main()
