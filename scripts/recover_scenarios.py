#!/usr/bin/env python3
"""Disturbance scenarios for the explicit recover skill (RGB-D, rule planner).

Every scenario is a real dynamic episode with a declared, configurable
disturbance (see Simulation.apply_disturbances). Default model: fillet +
knife6 (occlusion = opaque sheet over the perception camera lens);
--legacy runs the first-round box tissue (occlusion = markers vanish). Expected outcomes are stated
up front; failures are kept and reported, not removed.
"""
import argparse,json,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

SCENARIOS=[
 ('occlusion_2.5s_during_cut',{'dist_occlusion_start':13.,'dist_occlusion_duration':2.5},'recover -> complete'),
 ('occlusion_6s_during_cut',{'dist_occlusion_start':13.,'dist_occlusion_duration':6.},'recover (several observe attempts) -> complete'),
 ('occlusion_persistent',{'dist_occlusion_start':13.,'dist_occlusion_duration':200.},'recover fails safely -> abort'),
 ('slip_push_3.5N_early',{'dist_push_start':13.,'dist_push_duration':.4,'dist_push_force':3.5},'recover -> complete'),
 ('slip_push_3.5N_late',{'dist_push_start':16.,'dist_push_duration':.4,'dist_push_force':3.5},'recover -> complete'),
 ('slip_push_3.5N_seed501',{'seed':501,'position_jitter':.004,'yaw_jitter':.08,'dist_push_start':14.,'dist_push_duration':.4,'dist_push_force':3.5},'recover -> complete'),
 ('slip_push_5N_lost',{'dist_push_start':13.,'dist_push_duration':.4,'dist_push_force':5.},'tissue leaves workspace -> recover fails safely -> abort'),
 ('knife_overload_15N',{'dist_knife_push_start':13.,'dist_knife_push_duration':.5,'dist_knife_push_force':15.},'overload: no recover offered -> abort'),
]

# Fillet (0.141 kg vs 0.2 kg box): the 3.5 N / 0.4 s box push slides the
# fillet out from under the pad and off the board, so the slip pushes were
# re-chosen on tuning seed 1000 (runs/pp_*: 2.5 N / 0.2 s -> ~50 mm slip, stays
# on the board). 3.5 N / 0.4 s is kept as the 'lost' case.
SCENARIOS_FILLET=[
 ('occlusion_2.5s_during_cut',{'dist_occlusion_start':13.,'dist_occlusion_duration':2.5},'recover -> complete'),
 ('occlusion_6s_during_cut',{'dist_occlusion_start':13.,'dist_occlusion_duration':6.},'recover (several observe attempts) -> complete'),
 ('occlusion_persistent',{'dist_occlusion_start':13.,'dist_occlusion_duration':200.},'recover fails safely -> abort'),
 ('slip_push_2.5N_early',{'dist_push_start':13.,'dist_push_duration':.2,'dist_push_force':2.5},'recover -> complete'),
 ('slip_push_2.5N_late',{'dist_push_start':16.,'dist_push_duration':.2,'dist_push_force':2.5},'recover -> complete'),
 ('slip_push_2.5N_seed501',{'seed':501,'position_jitter':.004,'yaw_jitter':.08,'dist_push_start':14.,'dist_push_duration':.2,'dist_push_force':2.5},'recover -> complete'),
 ('slip_push_3.5N_lost',{'dist_push_start':13.,'dist_push_duration':.4,'dist_push_force':3.5},'tissue leaves workspace -> recover fails safely -> abort'),
 ('knife_overload_15N',{'dist_knife_push_start':13.,'dist_knife_push_duration':.5,'dist_knife_push_force':15.},'overload: no recover offered -> abort'),
]

def run(item,root):
    import os;os.environ.setdefault('MUJOCO_GL','egl')
    from dualcut.config import Config
    from dualcut.run import episode
    name,over,expected=item;over=dict(over)
    base={'tissue_model':'box','knife_model':'box'} if over.pop('_legacy',False) else {}
    s=episode(Config.load(**base,**over),Path(root)/name,'rgbd','force')
    return {'case':name,'overrides':over,'expected':expected,'success':s['success'],'failure':s['failure'],
            'vision_verified':s['vision_verified'],'broken_fraction':s['broken_fraction'],
            'skills':[f"{e['choice']}:{e['status']}" for e in s['events']],'recover_log':s['recover_log'],
            'peak_force_norm_N':s['peak_force_norm_N'],'sim_seconds':s['sim_seconds']}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='runs/recover_scenarios');p.add_argument('--jobs',type=int,default=8);p.add_argument('--legacy',action='store_true');a=p.parse_args()
    items=[(n,{**o,'_legacy':True},e) for n,o,e in SCENARIOS] if a.legacy else list(SCENARIOS_FILLET)
    root=Path(a.out);root.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(a.jobs) as ex:rows=list(ex.map(run,items,[root]*len(items)))
    (root/'RECOVER.json').write_text(json.dumps(rows,indent=2)+'\n')
    lines=['# Recover-skill disturbance scenarios (RGB-D, rule planner, vision_probe verification)','',
           '| scenario | expected | outcome | failure | recoveries | broken | vision_verified | skill sequence |','|---|---|---|---|---:|---:|---|---|']
    for r in rows:
        lines.append(f"| {r['case']} | {r['expected']} | {'COMPLETE' if r['success'] else 'ABORTED/FAILED'} | {r['failure'] or ''} | {len(r['recover_log'])} | {r['broken_fraction']:.2f} | {r['vision_verified']} | {' '.join(r['skills'])} |")
    (root/'RECOVER.md').write_text('\n'.join(lines)+'\n');print('\n'.join(lines))
