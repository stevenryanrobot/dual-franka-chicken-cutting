#!/usr/bin/env python3
"""Formal experiment (TECHNICAL_PLAN §13): 30 nominal (seeds 200-229) and
30 perturbed (seeds 300-329) RGB-D trials per group, frozen config hash.

Groups (same material, force limits, vision input and seeds; same safety
watchdog for all):
  A  fixed feed speed + rule order, no recover skill (max_recoveries=0)
  B  force feedback  + rule order, no recover skill (max_recoveries=0)
  C  force feedback  + rule planner with explicit recover (max_recoveries=2)
  D  force feedback  + GPT planner -> BLOCKED here (no OPENAI_API_KEY); not run,
     never substituted by a mock or another model.

Perturbation per seed (independent RNG seeded with the trial seed): position
jitter 4 mm, yaw jitter +-0.08 rad, wrist force noise 0.05 N, fracture Gc
uniform in [8,18] J/m^2, and one injected disturbance during the cut
(marker occlusion 2-4 s, or a 3.5 N lateral push for 0.4 s) at t in [12,17] s.
All trials, including failures, are kept.
"""
import argparse,json,sys,hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np

GROUPS={'A_fixed_rule':('fixed',0),'B_force_rule':('force',0),'C_force_rule_recover':('force',2)}

def perturbation(seed):
    r=np.random.default_rng(10_000+seed)
    o={'position_jitter':.004,'yaw_jitter':.08,'force_noise':.05,'fracture_gc':float(np.round(r.uniform(8,18),2))}
    t=float(np.round(r.uniform(12,17),2))
    if r.random()<.5:o.update(dist_occlusion_start=t,dist_occlusion_duration=float(np.round(r.uniform(2,4),2)))
    else:o.update(dist_push_start=t,dist_push_duration=.4,dist_push_force=3.5)
    return o

def trials():
    out=[]
    for g,(controller,rec) in GROUPS.items():
        for seed in range(200,230):out.append((g,'nominal',seed,controller,{'seed':seed,'position_jitter':.004,'max_recoveries':rec}))
        for seed in range(300,330):out.append((g,'perturbed',seed,controller,{'seed':seed,'max_recoveries':rec,**perturbation(seed)}))
    return out

def run(item,root):
    import os;os.environ.setdefault('MUJOCO_GL','egl')
    from dualcut.config import Config
    from dualcut.run import episode
    g,split,seed,controller,over=item
    s=episode(Config.load(**over),Path(root)/g/split/f'seed_{seed:03d}','rgbd',controller)
    return {'group':g,'split':split,'seed':seed,'controller':controller,'overrides':over,'success':s['success'],'failure':s['failure'],
            'vision_verified':s['vision_verified'],'broken_fraction':s['broken_fraction'],'recoveries':len(s['recover_log']),
            'peak_force_norm_N':s['peak_force_norm_N'],'force_p95_N':s['force_p95_N'],'max_lateral_error_m':s['max_lateral_error_m'],
            'peak_hold_force_norm_N':s['peak_hold_force_norm_N'],'forbidden_contact_events':s['forbidden_contact_events'],
            'sim_seconds':s['sim_seconds'],'wall_seconds':s['wall_seconds'],'config_sha256':s['config_sha256'],
            'skills':[e['choice']+':'+e['status'] for e in s['events']],
            'illegal_tool_calls':sum(e['status']=='REJECTED' for e in s['events'])}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--out',default='runs/formal');ap.add_argument('--jobs',type=int,default=10);a=ap.parse_args()
    root=Path(a.out);root.mkdir(parents=True,exist_ok=True)
    from dualcut.config import Config
    base=Config.load();items=trials()
    freeze={'base_config_sha256':base.digest(),'code_sha256':hashlib.sha256(b''.join(p.read_bytes() for p in sorted(Path('src/dualcut').glob('*.py')))).hexdigest(),
            'trials':[{'group':g,'split':s,'seed':seed,'controller':c,'overrides':o} for g,s,seed,c,o in items]}
    (root/'FREEZE.json').write_text(json.dumps(freeze,indent=2)+'\n')
    with ProcessPoolExecutor(a.jobs) as ex:rows=list(ex.map(run,items,[root]*len(items)))
    (root/'RESULTS.json').write_text(json.dumps(rows,indent=2)+'\n')
    L=['# Formal experiment (§13) — RGB-D, synthetic tissue, predefined seam','',f"base config sha256 `{freeze['base_config_sha256'][:16]}`, code sha256 `{freeze['code_sha256'][:16]}`",'',
       'Targets: nominal >= 27/30; perturbed (recovery) >= 24/30; no non-finite state, no illegal tool call, no forbidden collision.','',
       '| group | split | success | vision_verified | mean peak |F| N | p95 Fz N (mean) | max lateral err mm | recoveries used | illegal tool calls | forbidden contacts |',
       '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for g in GROUPS:
        for sp in ('nominal','perturbed'):
            R=[r for r in rows if r['group']==g and r['split']==sp]
            L.append(f"| {g} | {sp} | {sum(r['success'] for r in R)}/{len(R)} | {sum(r['vision_verified'] for r in R)}/{len(R)} | {np.mean([r['peak_force_norm_N'] for r in R]):.2f} | {np.mean([r['force_p95_N'] for r in R]):.2f} | {1000*max(r['max_lateral_error_m'] for r in R):.2f} | {sum(r['recoveries'] for r in R)} | {sum(r['illegal_tool_calls'] for r in R)} | {sum(r['forbidden_contact_events'] for r in R)} |")
    L+=['','| D_force_gpt | both | BLOCKED: OPENAI_API_KEY not configured; not run, not substituted |||||||||','','## Failure breakdown','']
    for g in GROUPS:
        for sp in ('nominal','perturbed'):
            fails={}
            for r in rows:
                if r['group']==g and r['split']==sp and not r['success']:fails.setdefault((r['failure'] or '?').split(':')[0],[]).append(r['seed'])
            if fails:L.append(f"- {g}/{sp}: "+'; '.join(f"{k} x{len(v)} (seeds {v})" for k,v in fails.items()))
    (root/'REPORT.md').write_text('\n'.join(L)+'\n');print('\n'.join(L))
