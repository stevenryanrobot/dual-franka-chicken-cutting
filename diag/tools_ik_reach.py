"""IK reachability of the knife6 right-arm TCP (and matching left support pose).

Grid: x in [0.35,0.55], y in [-0.08,0.08], z in [table_z-0.005, table_z+0.12],
knife yaw (edge line about world z) +-30 deg around the cutting direction.
Reports IK success, joint-limit margins and forbidden contacts (board /
self / other arm) using control.Arm.solve and Simulation.forbidden_contacts.

usage: diag/tools_ik_reach.py [--variants] [--quick] [--out runs/tools_preview/ik_reach.json]
"""
import sys,os,json,itertools,time,argparse
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import numpy as np,mujoco as mj
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut import tools
from dualcut.skills import rot_z,PAD_R

def grid(cfg,quick=False):
    n=3 if quick else 5
    xs=np.linspace(.35,.55,n);ys=np.linspace(-.08,.08,n)
    zs=cfg.table_z+np.array([-.005,.002,.02,.045,.07,.095,.12] if not quick else [-.005,.03,.12])
    yaws=np.radians([-30,-15,0,15,30] if not quick else [-30,0,30])
    return xs,ys,zs,yaws

def margins(arm,q):
    return float(np.min(np.r_[q-(arm.low-.015),(arm.high+.015)-q]))

def classify(bad,left_prefix='left_'):
    kinds=set()
    for a,b,dist in bad:
        names={a,b}
        if 'board' in names:kinds.add('board')
        elif any(n.startswith('left') or n in('hold_pad',) for n in names) and any(n.startswith('right') or n.startswith('knife') or n.startswith('bracket') for n in names):kinds.add('cross_arm')
        else:kinds.add('self')
    return kinds

def sweep(sim,base_yaw=0.,quick=False,left=True):
    c=sim.cfg;xs,ys,zs,yaws=grid(c,quick)
    home_r=sim.data.qpos[sim.right.qidx].copy();home_l=sim.data.qpos[sim.left.qidx].copy()
    rows=[];left_cache={}
    # left support pose per (x,y,yaw): pad 27 mm beside the seam on a 25 mm tissue
    for x,y,yaw in itertools.product(xs,ys,yaws):
        a=base_yaw+yaw;n=np.array([-np.sin(a),np.cos(a),0.])
        if np.cos(base_yaw)<0:n=-n            # pad stays on the left-arm side
        if not left:left_cache[(x,y,yaw)]=(home_l,True);continue
        p=np.array([x,y,c.table_z+.025])-.027*n
        R=rot_z(yaw)@PAD_R
        q,ok=sim.left.solve(p,R,seed=home_l,max_iter=600)
        left_cache[(x,y,yaw)]=(q,ok)
    for x,y,yaw in itertools.product(xs,ys,yaws):
        seed=home_r;ql,okl=left_cache[(x,y,yaw)]
        for z in sorted(zs,reverse=True):          # descend like a cut, warm start
            R=rot_z(base_yaw+yaw)
            q,ok=sim.right.solve([x,y,z],R,seed=seed,max_iter=600)
            if not ok:q,ok=sim.right.solve([x,y,z],R,seed=home_r,max_iter=600)
            d=sim.right.plan_data;d.qpos[:]=sim.data.qpos;d.qpos[sim.right.qidx]=q;d.qpos[sim.left.qidx]=ql
            mj.mj_forward(sim.model,d);bad=sim.forbidden_contacts(d)
            kinds=classify(bad)
            rows.append(dict(x=float(x),y=float(y),z=float(z-c.table_z),yaw=float(np.degrees(yaw)),ok=bool(ok),left_ok=bool(okl),
                             margin=margins(sim.right,q),left_margin=margins(sim.left,ql),contacts=sorted(kinds),
                             first=[list(map(str,b[:2])) for b in bad[:2]]))
            if ok:seed=q
    return rows

def summarize(rows,label):
    r=np.array([x['ok'] for x in rows]);l=np.array([x['left_ok'] for x in rows])
    m=np.array([x['margin'] for x in rows]);ml=np.array([x['left_margin'] for x in rows])
    z=np.array([x['z'] for x in rows])
    above=z>=0.001
    col=np.array([bool(x['contacts']) for x in rows])
    kinds={}
    for x in rows:
        if x['z']>=.001:
            for k in x['contacts']:kinds[k]=kinds.get(k,0)+1
    s=dict(label=label,n=len(rows),ik_success=float(r.mean()),left_ik_success=float(l.mean()),
           min_margin_rad=float(m[r].min()) if r.any() else None,p5_margin_rad=float(np.percentile(m[r],5)) if r.any() else None,
           left_min_margin_rad=float(ml[l].min()) if l.any() else None,
           collision_free_above_board=float((~col[above]&r[above]).mean()),contact_kinds_above_board=kinds,
           below_board_points_board_contact=float(np.mean(['board' in x['contacts'] for x in rows if x['z']<0])) if (~above).any() else None)
    return s

def run(variant,quick,base_yaw,left=True):
    variant=dict(variant);model=variant.pop('knife_model','knife6')
    old={k:getattr(tools,k) for k in variant}
    for k,v in variant.items():setattr(tools,k,v)
    try:
        sim=Simulation(Config(knife_model=model))
        t=time.time();rows=sweep(sim,base_yaw,quick,left);sim.close()
    finally:
        for k,v in old.items():setattr(tools,k,v)
    return rows,time.time()-t

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--variants',action='store_true');ap.add_argument('--quick',action='store_true')
    ap.add_argument('--heights',type=float,nargs='*',default=[.16,.20,.25]);ap.add_argument('--pitches',type=int,nargs='*',default=[-20,0,20])
    ap.add_argument('--tip-plus-only',action='store_true')
    ap.add_argument('--out',default=str(ROOT/'runs/tools_preview/ik_reach.json'));a=ap.parse_args()
    out={}
    variants=[('default',{})]
    if a.variants:
        variants=[('box_legacy',{'knife_model':'box'})]+[(f'H{h:.2f}_pitch{p:+d}',{'FLANGE_H':h,'FLANGE_PITCH':np.radians(p)}) for h in a.heights for p in a.pitches]
    for name,v in variants:
        for tip,base in (('tip+x',0.),('tip-x',np.pi)):
            if tip=='tip-x' and (a.variants or a.tip_plus_only):continue
            rows,dt=run(v,a.quick,base)
            s=summarize(rows,f'{name} {tip}');s['seconds']=dt;print(json.dumps(s),flush=True);out[f'{name} {tip}']=dict(summary=s,rows=rows)
    Path(a.out).parent.mkdir(parents=True,exist_ok=True)
    json.dump(out,open(a.out,'w'),indent=1);print('wrote',a.out)
