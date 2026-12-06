"""Ablation G, group A: calibrate the fixed feed speed (development seeds only).

  .venv/bin/python scripts/v3_ablation_calib.py --seeds 44000-44009 --workers 6

Runs SM (RulePlanner, rgbd, force admittance; = group B) on train_overrides(seed) and logs
every feed-admittance update of the cutting loop (wrist force, commanded speed) through
dualcut.v3.ablation.RecordingFeed. Per cut stroke:
  z_ref(k) = max(bottom, z_ref(k-1) - v_k dt)  (reconstructed; z_ref(0) = knife z of the first cut row)
  in-meat window = first cut tick whose knife-tissue force (material_force_z) > 0.05 N ...
                   ... to the earlier of: z_ref reaching the bottom, the last tick with contact.
  mean in-meat feed = (z_ref at window start - z_ref at window end) / window duration
                    = time-average of the effective z-reference descent rate in the window.
The fixed feed speed for group A = mean over seeds of the FIRST stroke's in-meat feed
(first stroke = the nominal through-cut; re-cuts after a failed verify are reported, not used).
Output: evidence/v3/calibration/fixed_feed/{fixed_feed.json, per_seed/<seed>.json, console.txt}
"""
import argparse,contextlib,io,json,os,sys,time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
REPO=Path(__file__).resolve().parents[1]
OUT=REPO/'evidence/v3/calibration/fixed_feed'
CONTACT_N=.05

def seeds(s):
    a,b=(s.split('-')+[s])[:2];return list(range(int(a),int(b)+1))

def one(seed):
    import numpy as np
    from dualcut.skills import SkillExecutor
    from dualcut.v3 import ablation as ab
    from dualcut.v3.scenarios import train_overrides
    from dualcut.v3.skill_episode import run_skill_episode
    import csv,tempfile,shutil
    feeds=[]
    class Rec(SkillExecutor):
        def __init__(self,*a,**k):
            super().__init__(*a,**k);self.feed=ab.RecordingFeed(self.feed,self.sim);feeds.append(self.feed)
    tmp=Path(tempfile.mkdtemp(prefix=f'g_calib_{seed}_'))
    buf=io.StringIO()
    with contextlib.redirect_stdout(buf),ab.executor_class(Rec):
        r=run_skill_episode(train_overrides(seed),tmp,planner='rule',suite='calib_G',scenario_kind='G_nominal',video=False)
    rows=list(csv.DictReader(open(tmp/'timeseries.csv')))
    cfg=json.loads((tmp/'config.json').read_text())
    shutil.rmtree(tmp)
    log=feeds[0].log if feeds else []
    bottom=cfg['table_z']+cfg['cut_bottom_clearance']
    # cut rows keyed by time (a row is recorded one control tick after its feed update)
    cut=[(float(x['t']),float(x['knife_z']),float(x['material_force_z']),float(x['force_z'])) for x in rows if x['phase']=='cut']
    # split the update log into strokes (gap in sim time > 2 control ticks)
    strokes=[];cur=[]
    for e in log:
        if cur and e[0]-cur[-1][0]>2.5*e[3]:strokes.append(cur);cur=[]
        cur.append(e)
    if cur:strokes.append(cur)
    out=[]
    for st in strokes:
        dt=st[0][3];t0=st[0][0];t1=st[-1][0]+dt
        cr=[c for c in cut if t0<c[0]<=t1+1e-9]
        if len(cr)<10:continue
        z=cr[0][1]+st[0][2]*dt;zref=[]
        for (t,f,v,_) in st:z=max(bottom,z-v*dt);zref.append(z)
        n=min(len(cr),len(zref));cr=cr[:n];zref=zref[:n];vs=[e[2] for e in st[:n]]
        contact=[i for i in range(n) if cr[i][2]>CONTACT_N]
        if not contact:out.append({'t_start':t0,'contact':False});continue
        i0=contact[0];ib=next((i for i in range(n) if zref[i]<=bottom+1e-9),n-1);i1=min(ib,contact[-1])
        if i1<=i0:out.append({'t_start':t0,'contact':True,'window_ticks':0});continue
        dur=(i1-i0)*dt;feed=(zref[i0]-zref[i1])/dur
        mf=[cr[i][3] for i in range(i0,i1+1)]
        out.append({'t_start':t0,'contact':True,'t_contact':cr[i0][0],'t_window_end':cr[i1][0],'window_s':dur,
                    'window_end':'ref_at_bottom' if ib<=contact[-1] else 'contact_lost',
                    'z_ref_window_start':zref[i0],'z_ref_window_end':zref[i1],'mean_in_meat_feed_mps':feed,
                    'mean_commanded_speed_in_window_mps':float(np.mean(vs[i0:i1+1])),
                    'max_commanded_speed_mps':float(max(vs)),'air_approach_s':cr[i0][0]-t0,
                    'mean_wrist_force_z_in_window_N':float(np.mean(mf)),'peak_wrist_force_z_in_window_N':float(max(mf)),
                    'stroke_ticks':len(st)})
    res={'seed':seed,'success':r['success'],'failure_reason':r['failure_reason'],'sim_seconds':r['sim_seconds'],
         'peak_knife_force_N':r['peak_knife_force_N'],'git_commit':r['git_commit'],'overrides':r['overrides'],
         'skills':[e['skill'] for e in r['skills']],'strokes':out,'console':buf.getvalue()}
    return res

def main():
    a=argparse.ArgumentParser();a.add_argument('--seeds',default='44000-44009');a.add_argument('--workers',type=int,default=6);a=a.parse_args()
    S=seeds(a.seeds);(OUT/'per_seed').mkdir(parents=True,exist_ok=True)
    if not all(44000<=s<=44099 for s in S):sys.exit('cut_w4 development seeds are 44000-44099')
    with ProcessPoolExecutor(min(a.workers,6)) as ex:R=list(ex.map(one,S))
    import numpy as np
    for r in R:(OUT/'per_seed'/f"{r['seed']}.json").write_text(json.dumps(r,indent=2)+'\n')
    first=[r['strokes'][0]['mean_in_meat_feed_mps'] for r in R if r['strokes'] and 'mean_in_meat_feed_mps' in r['strokes'][0]]
    allw=[s['mean_in_meat_feed_mps'] for r in R for s in r['strokes'] if 'mean_in_meat_feed_mps' in s]
    v=float(np.mean(first))
    summ={'fixed_feed_speed_mps':v,'definition':__doc__.split('Output:')[0].strip(),
          'dev_seeds':S,'scene':'train_overrides(seed) (= G_nominal definition), SM rgbd force admittance, no video',
          'n_seeds_used':len(first),'first_stroke_feed_mps':first,'first_stroke_std_mps':float(np.std(first,ddof=1)) if len(first)>1 else None,
          'first_stroke_min_max_mps':[float(min(first)),float(max(first))],
          'all_strokes_mean_mps':float(np.mean(allw)),'all_strokes_n':len(allw),
          'admittance':{'target_force_N':2.0,'force_gain':.004,'feed_limit_mps':.008,'retract_limit_mps':.004,'ref_accel_mps2':.1},
          'episodes':[{k:r[k] for k in ('seed','success','failure_reason','sim_seconds','peak_knife_force_N','skills')} for r in R],
          'git_commit':R[0]['git_commit'],'created':time.strftime('%F %T %Z')}
    (OUT/'fixed_feed.json').write_text(json.dumps(summ,indent=2)+'\n')
    print(json.dumps({k:summ[k] for k in ('fixed_feed_speed_mps','first_stroke_feed_mps','first_stroke_std_mps','all_strokes_mean_mps')},indent=1))
    for r in R:print(r['seed'],r['success'],r['failure_reason'],[round(s.get('mean_in_meat_feed_mps',float('nan'))*1000,3) for s in r['strokes']])

if __name__=='__main__':main()
