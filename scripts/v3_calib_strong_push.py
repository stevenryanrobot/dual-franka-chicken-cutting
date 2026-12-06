"""Strong slip push calibration (scene calibration, development seeds only).

User decision (BOSS_BRIEF_v3, 12-05 evening, point 2): a "strong push" S2
sub-class whose slip clearly exceeds the 12 mm TISSUE_SLIP gate (target
15-25 mm), meat still on the board and observable. The 12 mm gate is NOT
changed. Slip is measured with simulator truth (node-mean displacement along
the push direction, world +y): this is a property of the scene, not a method
input. The push is triggered by simulation time (same draw as slip_push:
t0 ~ U[13,17] s, i.e. during the first cut), method independent.

Phases (idempotent: one JSON per trial, finished trials are skipped):
  grid  seeds 40200-40209 x commanded hand-push distance (0.3 s, cap 8 N); SM runs only until the first
        skill that ends >= 2 s after the push (the cut is stopped by the
        slip gate or ends), slip from the node mean.
  full  chosen (distance, duration) on seeds 40200-40219: full SM episodes;
        slip distribution + whether SM raised TISSUE_SLIP / ran recover
        (only to confirm the scene does what it is meant to; parameters are
        not tuned on SM success).

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_calib_strong_push.py grid --workers 8
  ... full --distance X --duration T --workers 10
Outputs: evidence/v3/calibration/strong_push/{grid,full}/<trial>.json, summary_<phase>.json
"""
import argparse,json,os,sys,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
os.environ.setdefault('MUJOCO_GL','egl')

ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'evidence/v3/calibration/strong_push'
DATA=Path.home()/'Documents/chicken_cutting/data_v3/calibration/strong_push'
GRID_SEEDS=list(range(40200,40210));FULL_SEEDS=list(range(40200,40220))
# first coarse grid (5/7.5/10 N x 0.2/0.4 s, seeds 40200-40204) kept in grid_superseded_coarse/: 5 N already
# flung the meat off the board on 2/5 seeds (pad lost contact), so the grid was lowered.
# second grid (constant force 3/3.5/4 N) also bimodal -> grid_superseded_force_fine/ (see SUPERSEDED_README.md).
# Strong push = displacement-bounded hand push (cfg.dist_push_distance): grid over the commanded distance.
GRID_DIST=(.020,.025,.030);GRID_DUR=(.3,);FMAX=8.
PASSIVE_S=1.5   # grid: after the first failed skill the method stops acting; the scene is observed for this long

def overrides(seed,dist,duration,fmax=FMAX):
    from dualcut.v3.scenarios import s2_overrides
    o=s2_overrides('slip_push_weak',seed)          # same push start draw as slip_push / slip_push_weak
    o.update(dist_push_force=float(fmax),dist_push_duration=float(duration),dist_push_distance=float(dist));return o

def slip_from_rows(rows,t0,horizon=PASSIVE_S):
    t=np.array([r['t'] for r in rows]);y=np.array([r['tissue_y'] for r in rows]);x=np.array([r['tissue_x'] for r in rows])
    pre=t<t0
    if not pre.any():return None
    y0=y[pre][-1];x0=x[pre][-1];w=(t>=t0)&(t<=t0+horizon)
    if not w.any():return None
    dy=y[w]-y0;k=int(np.argmax(dy));after=(t>=t0+horizon-.05)&(t<=t0+horizon+.05)
    return {'slip_peak_y_mm':float(1000*dy.max()),'t_peak_s':float(t[w][k]),
            'slip_at_horizon_y_mm':float(1000*(y[after].mean()-y0)) if after.any() else None,
            'slip_peak_x_mm':float(1000*np.max(np.abs(x[w]-x0))),'horizon_s':horizon,
            'pad_contact_lost':bool(np.min([r['hold_force_z'] for r in rows if t0<=r['t']<=t0+horizon])<.2)}

def on_board(sim):
    p,_=sim.nodes();c=sim.cfg
    return bool(np.all(np.abs(p[:,0]-c.center_x)<.24) and np.all(np.abs(p[:,1])<.23) and np.all(p[:,2]>c.table_z-.005))

def grid_trial(args):
    seed,dist,dur=args;name=f'seed{seed}_X{1000*dist:g}mm_T{dur:g}';path=OUT/'grid'/f'{name}.json'
    if path.exists():return json.loads(path.read_text())
    from dualcut.config import Config
    from dualcut.simulation import Simulation
    from dualcut.skills import SkillExecutor
    from dualcut.agent import RulePlanner
    from dualcut.vision import observe,ObservationError
    ov=overrides(seed,dist,dur);cfg=Config.load(**ov);t0=cfg.dist_push_start;w0=time.time()
    sim=Simulation(cfg);ex=SkillExecutor(sim,'rgbd','force');pl=RulePlanner(cfg.max_recoveries);skills=[]
    try:
        for _ in range(cfg.max_agent_steps):
            ch=pl.choose(ex.snapshot());r=ex.execute(ch);skills.append([ch,r.status,r.detail[:120],round(r.sim_time,2)])
            if r.status=='FAILED' or ex.state in ('COMPLETE','ABORTED') or sim.data.time>=t0+PASSIVE_S:break
        # pure push response: the method stops acting at its first fault; arms keep their last commands
        end=max(float(sim.data.time),t0)+PASSIVE_S;passive_error=None
        try:
            while sim.data.time<end:ex.tick('calib_passive',update_hold=ex.holding)
        except Exception as e:passive_error=f'{type(e).__name__}: {e}'
        try:observe(sim,'rgbd');observable=True
        except ObservationError as e:observable=str(e)
        res={'seed':seed,'distance_m':dist,'force_cap_N':FMAX,'duration_s':dur,'push_start_s':t0,
             **(slip_from_rows(sim.rows,t0) or {}),'tissue_slip_raised':any('TISSUE_SLIP' in s[2] for s in skills),
             'on_board':on_board(sim),'observable_after':observable,'passive_error':passive_error,'skills':skills,'wall_s':time.time()-w0,
             'fl_mesh':ov['fl_mesh'],'fl_k':ov['fl_k'],'tissue_friction':ov['tissue_friction']}
    finally:sim.close()
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(res,indent=1));tmp.rename(path)
    return res

def full_trial(args):
    seed,dist,dur=args;tag=f'X{1000*dist:g}mm_T{dur:g}';name=f'seed{seed}';path=OUT/f'full_{tag}'/f'{name}.json'
    if path.exists():return json.loads(path.read_text())
    from dualcut.v3.skill_episode import run_skill_episode
    ov=overrides(seed,dist,dur);out=DATA/f'full_{tag}'/name
    r=run_skill_episode(ov,out,planner='rule',suite='calibration',scenario_kind='slip_push_strong_calib',video=False)
    import csv
    rows=[{k:(v if k=='phase' else float(v)) for k,v in row.items()} for row in csv.DictReader(open(out/'timeseries.csv'))]
    res={'seed':seed,'distance_m':dist,'force_cap_N':FMAX,'duration_s':dur,'push_start_s':ov['dist_push_start'],**(slip_from_rows(rows,ov['dist_push_start']) or {}),
         'tissue_slip_raised':any(e['status']=='FAILED' and 'TISSUE_SLIP' in e['detail'] for e in r['skills']),
         'sm_recoveries':r['recoveries'],'sm_success':r['success'],'failure_reason':r['failure_reason'],
         'skills':[[e['skill'],e['status'],round(e['sim_time'],2)] for e in r['skills']],'eval':{k:r['eval'][k] for k in ('valid_pieces','extra_strips','cut_position_ok')},
         'sim_seconds':r['sim_seconds'],'wall_seconds':r['wall_seconds'],'git_commit':r['git_commit'],'fl_mesh':ov['fl_mesh']}
    path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(res,indent=1));tmp.rename(path)
    return res

def stats(v):
    v=np.array([x for x in v if x is not None],float)
    return {'n':int(len(v)),'min':float(v.min()),'p25':float(np.percentile(v,25)),'median':float(np.median(v)),'p75':float(np.percentile(v,75)),'max':float(v.max())} if len(v) else {}

def main():
    a=argparse.ArgumentParser();a.add_argument('phase',choices=['grid','full']);a.add_argument('--workers',type=int,default=8)
    a.add_argument('--distance',type=float);a.add_argument('--duration',type=float);a=a.parse_args()
    OUT.mkdir(parents=True,exist_ok=True)
    if a.phase=='grid':
        jobs=[(s,x,d) for x in GRID_DIST for d in GRID_DUR for s in GRID_SEEDS]
        with ProcessPoolExecutor(a.workers) as ex:res=list(ex.map(grid_trial,jobs))
        summ={}
        for f in GRID_DIST:
            for d in GRID_DUR:
                rr=[r for r in res if r['distance_m']==f and r['duration_s']==d]
                summ[f'X{1000*f:g}mm_T{d:g}']={'slip_peak_y_mm':stats([r.get('slip_peak_y_mm') for r in rr]),
                                        'tissue_slip_raised':sum(r['tissue_slip_raised'] for r in rr),'n':len(rr),
                                        'in_15_25mm':sum(1 for r in rr if 15<=(r.get('slip_peak_y_mm') or 0)<=25),
                                        'pad_contact_lost':sum(bool(r.get('pad_contact_lost')) for r in rr),
                                        'on_board':sum(r['on_board'] for r in rr),'observable':sum(r['observable_after'] is True for r in rr),
                                        'watchdog':[s[2] for r in rr for s in r['skills'] if s[1]=='FAILED' and 'TISSUE_SLIP' not in s[2]]}
        (OUT/'summary_grid.json').write_text(json.dumps(summ,indent=1));print(json.dumps(summ,indent=1))
    else:
        jobs=[(s,a.distance,a.duration) for s in FULL_SEEDS]
        with ProcessPoolExecutor(a.workers) as ex:res=list(ex.map(full_trial,jobs))
        summ={'distance_m':a.distance,'force_cap_N':FMAX,'duration_s':a.duration,'seeds':FULL_SEEDS,'slip_peak_y_mm':stats([r.get('slip_peak_y_mm') for r in res]),
              'in_target_15_25mm':sum(1 for r in res if r.get('slip_peak_y_mm') is not None and 15<=r['slip_peak_y_mm']<=25),
              'above_12mm':sum(1 for r in res if (r.get('slip_peak_y_mm') or 0)>12),
              'tissue_slip_raised':sum(r['tissue_slip_raised'] for r in res),'sm_recover_ran':sum(r['sm_recoveries']>0 for r in res),
              'sm_success':sum(r['sm_success'] for r in res),'failure_reasons':sorted({str(r['failure_reason']) for r in res}),
              'per_seed':[{k:r.get(k) for k in ('seed','push_start_s','slip_peak_y_mm','tissue_slip_raised','sm_recoveries','sm_success','failure_reason')} for r in res]}
        (OUT/f'summary_full_X{1000*a.distance:g}mm_T{a.duration:g}.json').write_text(json.dumps(summ,indent=1));print(json.dumps(summ,indent=1))

if __name__=='__main__':main()
