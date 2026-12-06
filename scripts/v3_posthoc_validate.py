"""Development validation of the evaluator-side vision_probe (dualcut.v3.posthoc).

Development seeds only (46000-46049, chosen by cut_w3 and listed in
evidence/v3/posthoc_validation/README.md). Thresholds are the v2 ones, not tuned.

Cases (episode end states the formal runners will hand to probe_after):
  sm_full      SM (RulePlanner) to the end: cut, retract, verify, release  (AG/SM style)
  knife_in     observe/stabilize/align/cut, stop at CUT_DONE: knife at the bottom of the
               cut inside the meat, pad still pressing                      (DP style)
  partial_in   as knife_in with cut_timeout = T s (cut stopped mid-depth), knife in meat
  partial_rel  partial cut, then retract + release (pad lifted)
  dp           preview DP-state checkpoint rollout (whatever it does)
  slip_full    sm_full on s2_overrides('slip_push', seed)

  .venv/bin/python scripts/v3_posthoc_validate.py --jobs 4      (resumable: skips cases with result.json)
"""
import argparse,json,os,sys,time
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
os.environ.setdefault('MUJOCO_GL','egl')
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
OUT=ROOT/'evidence/v3/posthoc_validation'
DP_CKPT=Path.home()/'Documents/chicken_cutting/data_v3/w3_posthoc/preview_dpstate_best.pt'

CASES=[('sm_full',46000,None),('sm_full',46001,None),('sm_full',46002,None),
       ('knife_in',46003,None),('knife_in',46004,None),('knife_in',46005,None),
       ('partial_in',46006,3.),('partial_in',46007,5.),('partial_in',46008,7.),
       ('partial_rel',46009,4.),('partial_rel',46010,6.),('partial_rel',46011,8.),
       ('dp',46012,None),('dp',46013,None),('slip_full',46014,None),('partial_in',46015,0.)]

def run_case(case):
    kind,seed,T=case;name=f'{kind}_{seed}'+(f'_T{T:g}' if T is not None else '');d=OUT/name
    if (d/'result.json').exists():return json.loads((d/'result.json').read_text())
    import numpy as np
    from dualcut.config import Config
    from dualcut.simulation import Simulation
    from dualcut.skills import SkillExecutor
    from dualcut.agent import RulePlanner
    from dualcut.v3.scenarios import train_overrides,s2_overrides
    from dualcut.v3.evaluator import evaluate
    from dualcut.v3 import posthoc
    t0=time.perf_counter()
    ov=s2_overrides('slip_push',seed) if kind=='slip_full' else train_overrides(seed)
    if T is not None:ov['cut_timeout']=max(T,.01)
    cfg=Config.load(**ov);sim=Simulation(cfg)
    pre=posthoc.capture_pre(sim);log=[];method_err=None
    try:
        if kind=='dp':
            from dualcut.v3.dp.rollout import DPRunner
            r=DPRunner(sim,str(DP_CKPT),seed=0).run();log.append({k:r[k] for k in ('ended_by','watchdog','policy_steps')})
        else:
            ex=SkillExecutor(sim,'rgbd','force')
            if kind in ('sm_full','slip_full'):
                pl=RulePlanner(cfg.max_recoveries)
                for _ in range(cfg.max_agent_steps):
                    s=pl.choose(ex.snapshot());r=ex.execute(s);log.append([s,r.status,r.detail[:160]])
                    if ex.state in ('COMPLETE','ABORTED'):break
            else:
                seq=['observe','stabilize','align','cut']+(['retract','release'] if kind=='partial_rel' else [])
                if kind=='partial_rel':ex.verified=False
                for s in seq:
                    if s=='release':ex.state='RETRACTED'   # release without verify (dev end state only)
                    r=ex.execute(s);log.append([s,r.status,r.detail[:160]])
                    if r.status!='OK':break
    except Exception as e:method_err=f'{type(e).__name__}: {e}'
    ev=evaluate(sim,'halves')
    t1=time.perf_counter();probe=posthoc.probe_after(sim,pre,'halves')
    res={'case':name,'kind':kind,'seed':seed,'cut_timeout':T,'overrides':ov,'method_log':log,'method_error':method_err,
         'oracle_separated':ev['graph_separated_2x15'],'eval':ev,'pre':pre,'posthoc_probe':probe,
         'probe_wall_s':time.perf_counter()-t1,'wall_s':time.perf_counter()-t0}
    sim.close();tmp=d.with_name(d.name+'.tmp');tmp.mkdir(parents=True,exist_ok=True)
    (tmp/'result.json').write_text(json.dumps(res,indent=1,default=lambda o:o.item() if hasattr(o,'item') else str(o))+'\n')
    if d.exists():import shutil;shutil.rmtree(d)
    tmp.rename(d);return res

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--jobs',type=int,default=4);ap.add_argument('--only',default='')
    a=ap.parse_args();OUT.mkdir(parents=True,exist_ok=True)
    cases=[c for c in CASES if not a.only or c[0] in a.only.split(',')]
    with ProcessPoolExecutor(a.jobs) as pool:
        for r in pool.map(run_case,cases):
            p=r['posthoc_probe'];print(f"{r['case']:24s} oracle={r['oracle_separated']!s:5s} probe={p['status']:12s} vision={p.get('vision_separated')!s:5s} "
                                        f"{p.get('reason','')[:80]} wall={r['wall_s']:.0f}s",flush=True)
    rows=[json.loads((OUT/x/'result.json').read_text()) for x in sorted(os.listdir(OUT)) if (OUT/x/'result.json').exists()]
    cm={'TP':0,'FP':0,'FN':0,'TN':0,'UNDETERMINED':0};table=[]
    for r in rows:
        p=r['posthoc_probe'];o=r['oracle_separated']
        if p['status']!='OK':cm['UNDETERMINED']+=1;k='UND'
        else:
            v=p['vision_separated'];k=('TP' if v else 'FN') if o else ('FP' if v else 'TN');cm[k]+=1
        i=p.get('info') or {}
        table.append((r['case'],o,p['status'],p.get('vision_separated'),k,i.get('follow_ratio'),i.get('min_kerf_m'),
                      (p.get('line') or {}).get('slip_shift_n_m'),p.get('graph_changed_by_probe'),p.get('reason','')))
    (OUT/'confusion.json').write_text(json.dumps({'confusion':cm,'n':len(rows),'cases':[dict(zip(
        ('case','oracle_separated','status','vision_separated','cell','follow_ratio','min_kerf_m','slip_shift_n_m','graph_changed_by_probe','reason'),t)) for t in table]},indent=1)+'\n')
    print(json.dumps(cm))

if __name__=='__main__':main()
