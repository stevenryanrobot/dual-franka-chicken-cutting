"""Wrist F/T check for knife_model='knife6' using the simulation's own
bias-calibration path (Simulation.reset -> force_bias/torque_bias).

1. static: wrist sensor (world frame) = tool weight (subtree mass * g), both arms;
2. a known wrench at the knife TCP (1 N up, 1 N down, 1 N along x/y),
   applied through xfrc_applied on the tool body (force + moment transfer
   to the body COM): contact_force changes by F, contact_torque by r x F,
   r = TCP - wrist site;
3. same with the knife yawed 20 deg (re-calibrated bias), and on the left
   pad (1 N up at left_tcp).
Writes runs/tools_preview/force_check.json.
"""
import sys,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import numpy as np,mujoco as mj
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import rot_z

def apply_at(sim,arm,F,seconds=.6):
    d=sim.data;orig=sim.apply_disturbances;F=np.asarray(F,float)
    def inject():
        orig()
        p=d.site_xpos[arm.site];c=d.xipos[arm.body]
        d.xfrc_applied[arm.body,:3]+=F;d.xfrc_applied[arm.body,3:]+=np.cross(p-c,F)
    sim.apply_disturbances=inject
    try:sim.step_many(seconds)
    finally:sim.apply_disturbances=orig
    wrist=d.site_xpos[sim.model.site(arm.prefix+'wrist').id];tcp=d.site_xpos[arm.site]
    f=sim.contact_force(arm,False);t=sim.contact_torque(arm);exp_t=np.cross(tcp-wrist,F)
    return dict(F=F.tolist(),force=f.tolist(),force_err=float(np.linalg.norm(f-F)),torque=t.tolist(),
                expected_torque=exp_t.tolist(),torque_err=float(np.linalg.norm(t-exp_t)),r=(tcp-wrist).tolist())

def recalibrate(sim,arm):
    sim.step_many(.5)
    sim.force_bias[arm.prefix]=sim.sensor_force_world(arm).copy();sim.torque_bias[arm.prefix]=sim.sensor_torque_world(arm).copy()

if __name__=='__main__':
    sim=Simulation(Config(knife_model='knife6'));out={}
    for arm in (sim.right,sim.left):
        m=float(sim.model.body_subtreemass[arm.body]);f=sim.force_bias[arm.prefix]
        out[arm.prefix+'static']=dict(mass=m,weight=m*9.81,bias_world=f.tolist(),err=float(np.linalg.norm(f-[0,0,m*9.81])))
        print(arm.prefix,'tool mass %.3f kg weight %.4f N  bias %s'%(m,m*9.81,np.round(f,4)))
    for F in ([0,0,1.],[0,0,-1.],[1.,0,0],[0,1.,0]):
        r=apply_at(sim,sim.right,F);out[f'right_F{F}']=r
        print('right F',F,'dF err %.4f N  dT err %.5f Nm  T %s exp %s'%(r['force_err'],r['torque_err'],np.round(r['torque'],4),np.round(r['expected_torque'],4)))
        sim.step_many(.4)
    # yawed knife
    pos,_=sim.right.pose();q,ok=sim.right.solve(pos,rot_z(np.radians(20)),max_iter=400);assert ok
    sim.data.qpos[sim.right.qidx]=q;sim.right.command(q);mj.mj_forward(sim.model,sim.data);recalibrate(sim,sim.right)
    r=apply_at(sim,sim.right,[0,0,1.]);out['right_yaw20_up']=r
    print('right yaw20 up: dF err %.4f dT err %.5f'%(r['force_err'],r['torque_err']))
    r=apply_at(sim,sim.left,[0,0,1.]);out['left_up']=r
    print('left up: dF err %.4f dT err %.5f'%(r['force_err'],r['torque_err']))
    ok=all(v.get('force_err',v.get('err',0))<.03 and v.get('torque_err',0)<.003 for v in out.values())
    out['pass']=bool(ok);print('PASS' if ok else 'FAIL')
    p=ROOT/'runs/tools_preview/force_check.json';p.parent.mkdir(parents=True,exist_ok=True);json.dump(out,open(p,'w'),indent=1)
