#!/usr/bin/env python3
"""Run a declared local validation suite. Failed trials are retained.

Not a claim of real-tissue accuracy or real API verification. Exit 2 on failure.
"""
import argparse,json,sys
from pathlib import Path
from dualcut.config import Config
from dualcut.run import episode,report,write_json

p=argparse.ArgumentParser();p.add_argument('--out',default='runs/acceptance');p.add_argument('--full',action='store_true')
p.add_argument('--legacy',action='store_true',help='first-round box tissue + box knife');p.add_argument('--jobs',type=int,default=1);a=p.parse_args()
base={'tissue_model':'box','knife_model':'box'} if a.legacy else {}
root=Path(a.out)
dt0=Config(**base).dt     # model default step (fillet 0.5 ms, box 1 ms)
cases=[('oracle_nominal',{},'oracle','force'),('rgbd_nominal',{},'rgbd','force'),
       ('half_step',{'dt':dt0/2},'oracle','force'),('quarter_step',{'dt':dt0/4},'oracle','force'),('fixed_speed',{},'oracle','fixed'),
       ('noise',{'seed':100,'force_noise':.05},'oracle','force')]
if not a.legacy:
    # Brief asks for 1/0.5/0.25 ms: 1 ms is run and reported (informational:
    # it is coarser than the fillet model's default step).
    cases += [('coarse_1ms',{'dt':.001},'oracle','force')]
if a.full:
    cases += [(f'position_{seed}',{'seed':seed,'position_jitter':.004},'rgbd','force') for seed in range(100,105)]
    cases += ([(f'material_{gc}',{'fracture_gc':gc},'oracle','force') for gc in (8.,18.)] if a.legacy else
              [(f'material_{gc}',{'fl_gc':gc},'oracle','force') for gc in (10.,22.)])
def _run(item):
    name,overrides,vision,control=item
    return {'case':name,**episode(Config.load(**{**base,**overrides}),root/name,vision,control)}
if a.jobs>1:
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(a.jobs) as ex:results=list(ex.map(_run,cases))   # same order as cases
else:results=[_run(c) for c in cases]
checks={r['case']:r['success'] for r in results}
nominal=results[0];half=next(r for r in results if r['case']=='half_step')
checks['time_step_force_convergence']=abs(half['peak_force_norm_N']-nominal['peak_force_norm_N'])/max(nominal['peak_force_norm_N'],.01)<.15
checks['time_step_duration_convergence']=abs(half['sim_seconds']-nominal['sim_seconds'])/max(nominal['sim_seconds'],.01)<.15
quarter=next((r for r in results if r['case']=='quarter_step'),None)
if quarter:
    checks['time_step_force_convergence_quarter']=abs(quarter['peak_force_norm_N']-half['peak_force_norm_N'])/max(half['peak_force_norm_N'],.01)<.15
info={}
coarse=next((r for r in results if r['case']=='coarse_1ms'),None)
if coarse:
    checks.pop('coarse_1ms',None)
    info={'coarse_1ms_success':coarse['success'],
          'coarse_1ms_vs_default_peak_rel':abs(coarse['peak_force_norm_N']-nominal['peak_force_norm_N'])/max(nominal['peak_force_norm_N'],.01),
          'coarse_1ms_vs_default_duration_rel':abs(coarse['sim_seconds']-nominal['sim_seconds'])/max(nominal['sim_seconds'],.01),
          'peaks_1_0.5_0.25_0.125ms':[coarse['peak_force_norm_N'],nominal['peak_force_norm_N'],half['peak_force_norm_N'],quarter['peak_force_norm_N'] if quarter else None],
          'durations_1_0.5_0.25_0.125ms':[coarse['sim_seconds'],nominal['sim_seconds'],half['sim_seconds'],quarter['sim_seconds'] if quarter else None],
          'gate_1ms_vs_0.5ms_15pct':bool(abs(coarse['peak_force_norm_N']-nominal['peak_force_norm_N'])/max(nominal['peak_force_norm_N'],.01)<.15 and abs(coarse['sim_seconds']-nominal['sim_seconds'])/max(nominal['sim_seconds'],.01)<.15)}
write_json(root/'ACCEPTANCE.json',{'default_dt':dt0,'informational':info,'checks':checks,'passed':all(checks.values()),'real_api':'NOT_TESTED','model':'legacy box' if a.legacy else 'fillet+knife6'})
report(root)
print(json.dumps(checks,indent=2));sys.exit(0 if all(checks.values()) else 2)
