"""E3/E2 source data: replay of the preview SM episode P1_normal (train_overrides(40100),
development seed) with RulePlanner, rgbd, force - a real dynamic simulation.

Per camera frame (10 Hz) it saves two fixed views rendered by extra renderers
(rendering only; physics, perception camera and its resolution unchanged):
  overview  the scene camera 'overview' at 1280x960
  detail    a fixed oblique free camera on the fillet at 1280x960
plus node positions and link damage (npz), so the "before / during / after"
frames and the E2 link figure use the same real episode.

  MUJOCO_GL=egl .venv/bin/python scripts/v3_fig_e3_render.py
Output: ~/Documents/chicken_cutting/data_v3/w3_figs/e3_P1_normal/ (outside git; resumable = skip if done.json exists)
"""
import json,os,sys,time
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import numpy as np
import mujoco as mj
from PIL import Image
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor
from dualcut.agent import RulePlanner
from dualcut.v3.scenarios import train_overrides
from dualcut.v3.evaluator import evaluate,force_metrics

OUT=Path.home()/'Documents/chicken_cutting/data_v3/w3_figs/e3_P1_normal'
W,H=1280,960
# extra fixed close-up views (name: azimuth deg, elevation deg, distance m)
EXTRA={'close_az20':(20.,-45.,.36),'close_az110':(110.,-50.,.36),'close_az290':(290.,-50.,.36),'close_top':(90.,-85.,.33)}

def main():
    if (OUT/'done.json').exists():print('done already');return
    (OUT/'overview').mkdir(parents=True,exist_ok=True);(OUT/'detail').mkdir(exist_ok=True)
    ov=train_overrides(40100);cfg=Config.load(**ov);sim=Simulation(cfg)
    sim.model.vis.global_.offwidth=W;sim.model.vis.global_.offheight=H
    r_over=mj.Renderer(sim.model,height=H,width=W);r_det=mj.Renderer(sim.model,height=H,width=W)
    t=sim.tissue;c0=t.center.copy()
    cam=mj.MjvCamera();cam.type=mj.mjtCamera.mjCAMERA_FREE;cam.lookat[:]=[c0[0],c0[1],cfg.table_z+.02]
    cam.distance=.42;cam.azimuth=200.;cam.elevation=-38.
    extra={}
    for nm,(az,el,dist) in EXTRA.items():
        c_=mj.MjvCamera();c_.type=mj.mjtCamera.mjCAMERA_FREE;c_.lookat[:]=[c0[0],c0[1],cfg.table_z+.015];c_.azimuth=az;c_.elevation=el;c_.distance=dist
        extra[nm]=(mj.Renderer(sim.model,height=H,width=W),c_);(OUT/nm).mkdir(exist_ok=True)
    rec={'t':[],'phase':[],'broken':[],'nodes':[],'damage':[],'skill':[]};cur={'skill':None};k=[0]
    def frame(s):
        p=s.nodes()[0]
        for r,name,camera in ((r_over,'overview','overview'),(r_det,'detail',cam))+tuple((v[0],nm,v[1]) for nm,v in extra.items()):
            if s.meat is not None:s.meat.update(r,p)
            r.update_scene(s.data,camera=camera);Image.fromarray(r.render()).save(OUT/name/f'{k[0]:04d}.jpg',quality=93)
        rec['t'].append(float(s.data.time));rec['phase'].append(s.rows[-1]['phase'] if s.rows else 'start');rec['skill'].append(cur['skill'])
        rec['broken'].append(int(np.count_nonzero(t.damage>=1)));rec['nodes'].append(p.astype(np.float32));rec['damage'].append(t.damage.astype(np.float32))
        k[0]+=1
    frame(sim);ex=SkillExecutor(sim,'rgbd','force',frame);pl=RulePlanner(cfg.max_recoveries);events=[]
    for _ in range(cfg.max_agent_steps):
        s=pl.choose(ex.snapshot());cur['skill']=s;t0=float(sim.data.time);r=ex.execute(s)
        events.append({'skill':s,'t_start':t0,'t_end':r.sim_time,'status':r.status,'detail':r.detail});print(events[-1],flush=True)
        if ex.state in ('COMPLETE','ABORTED'):break
    ev=evaluate(sim,'halves');fm=force_metrics(sim.rows)
    np.savez_compressed(OUT/'state.npz',t=np.array(rec['t']),broken=np.array(rec['broken']),nodes=np.stack(rec['nodes']),
                        damage=np.stack(rec['damage']),edges=t.edges,local_rest=t.local_rest,node_mass=t.mass_lumped,
                        cos_fiber=t.cos_fiber,k=t.k,gc=t.gc,fiber_local=t.fiber_local,R0=t.R0,center=t.center)
    import csv
    with (OUT/'timeseries.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(sim.rows[0]));w.writeheader();w.writerows(sim.rows)
    prev=json.loads((ROOT/'evidence/v3/preview/SM_P1_normal/result.json').read_text())
    info={'scenario':'P1_normal = train_overrides(40100) (development seed)','overrides':ov,'method':'SM (RulePlanner), vision rgbd, controller force',
          'events':events,'eval':ev,'force_metrics':fm,'frames':k[0],'frame_phase':rec['phase'],'frame_skill':rec['skill'],
          'camera_detail':{'lookat':list(cam.lookat),'distance':cam.distance,'azimuth':cam.azimuth,'elevation':cam.elevation},'extra_cameras':{k:list(v) for k,v in EXTRA.items()},
          'matches_preview_eval':{'preview_mass_fractions':prev['eval']['mass_fractions'],'replay_mass_fractions':ev['mass_fractions'],
                                  'preview_broken':prev['eval']['broken_links_total'],'replay_broken':ev['broken_links_total'],
                                  'preview_sim_seconds':prev['sim_seconds'],'replay_sim_seconds':float(sim.data.time)},
          'real_dynamic_simulation':True,'note':'extra renderers only; perception camera top at 640x480 as in every v3 run'}
    (OUT/'done.json').write_text(json.dumps(info,indent=1,default=float)+'\n');print(json.dumps(info['matches_preview_eval']))

if __name__=='__main__':main()
