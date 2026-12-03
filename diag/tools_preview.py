"""Static preview renders of the knife6 tools (runs/tools_preview/).

Arms are placed (IK, preview only) in the cutting-ready pose: knife edge
25 mm above the tissue seam, support plate on the tissue next to the seam.
"""
import sys,os
os.environ.setdefault('MUJOCO_GL','egl')
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import numpy as np,mujoco as mj
from PIL import Image
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import rot_z,PAD_R

def ready_pose(s,yaw=0.,knife_dz=.025,pad=True):
    c=s.cfg;top=float(s.nodes()[0][:,2].max())
    targets=[(s.right,np.array([c.center_x,0,top+knife_dz]),rot_z(yaw))]
    if pad:targets.append((s.left,np.array([c.center_x,0,top+.0005])-.027*np.array([-np.sin(yaw),np.cos(yaw),0]),rot_z(yaw)@PAD_R))
    for arm,p,R in targets:
        q,ok=arm.solve(p,R,max_iter=600)
        assert ok,arm.prefix
        s.data.qpos[arm.qidx]=q;arm.command(q)
    mj.mj_forward(s.model,s.data)

def shot(s,out,lookat,dist,az,el,w=1280,h=960,fovy=None):
    r=mj.Renderer(s.model,height=h,width=w)
    cam=mj.MjvCamera();cam.lookat[:]=lookat;cam.distance=dist;cam.azimuth=az;cam.elevation=el
    r.update_scene(s.data,camera=cam);img=r.render();r.close()
    Image.fromarray(img).save(out);print(out)

if __name__=='__main__':
    tissue=sys.argv[1] if len(sys.argv)>1 else 'box'
    out=ROOT/'runs/tools_preview'/('' if tissue=='box' else tissue);out.mkdir(parents=True,exist_ok=True)
    cfg=Config(knife_model='knife6',tissue_model=tissue,image_width=1280,image_height=960)
    s=Simulation(cfg);c=cfg
    ready_pose(s)
    print('forbidden contacts',s.forbidden_contacts())
    shot(s,out/'overview_oblique.png',[c.center_x,0,c.table_z+.12],1.35,-140,-28)
    shot(s,out/'knife_closeup.png',[c.center_x-.03,0,c.table_z+.06],.42,-115,-14)
    shot(s,out/'knife_side.png',[c.center_x-.05,0,c.table_z+.10],.55,-90,-5)
    shot(s,out/'support_plate.png',[c.center_x,-.05,c.table_z+.08],.5,-30,-25)
    img=s.render('overview');Image.fromarray(img).save(out/'camera_overview.png')
    img=s.render('top');Image.fromarray(img).save(out/'camera_top.png')
