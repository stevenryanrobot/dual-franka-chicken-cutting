#!/usr/bin/env python3
"""Run a declared local validation suite. Failed trials are retained.

Not a claim of real-tissue accuracy or real API verification. Exit 2 on failure.
"""
import argparse,json,sys
from pathlib import Path
from dualcut.config import Config
from dualcut.run import episode,report,write_json

p=argparse.ArgumentParser();p.add_argument('--out',default='runs/acceptance');p.add_argument('--full',action='store_true');a=p.parse_args()
root=Path(a.out)
cases=[('oracle_nominal',{},'oracle','force'),('rgbd_nominal',{},'rgbd','force'),
       ('half_step',{'dt':.0005},'oracle','force'),('fixed_speed',{},'oracle','fixed'),
       ('noise',{'seed':100,'force_noise':.05},'oracle','force')]
if a.full:
    cases += [(f'position_{seed}',{'seed':seed,'position_jitter':.004},'rgbd','force') for seed in range(100,105)]
    cases += [(f'material_{gc}',{'fracture_gc':gc},'oracle','force') for gc in (8.,18.)]
results=[]
for name,overrides,vision,control in cases:
    result=episode(Config.load(**overrides),root/name,vision,control)
    results.append({'case':name,**result})
checks={r['case']:r['success'] for r in results}
nominal=results[0];half=next(r for r in results if r['case']=='half_step')
checks['time_step_force_convergence']=abs(half['peak_force_norm_N']-nominal['peak_force_norm_N'])/max(nominal['peak_force_norm_N'],.01)<.15
checks['time_step_duration_convergence']=abs(half['sim_seconds']-nominal['sim_seconds'])/max(nominal['sim_seconds'],.01)<.15
write_json(root/'ACCEPTANCE.json',{'checks':checks,'passed':all(checks.values()),'real_api':'NOT_TESTED'})
report(root)
print(json.dumps(checks,indent=2));sys.exit(0 if all(checks.values()) else 2)
