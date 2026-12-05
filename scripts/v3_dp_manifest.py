"""Write evidence/v3/dp_preview/demos_manifest.json (all recording attempts:
seed, kept, failure, sim/wall seconds, frames, sha256 of kept npz). Big data
stays in ~/Documents/chicken_cutting/data_v3/dp (not in git)."""
import glob,hashlib,json,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];D=Path(os.path.expanduser('~/Documents/chicken_cutting/data_v3/dp'))
out={'note':'SM demos (RulePlanner+SkillExecutor, rgbd, force, knife_contact_always=1); kept = SM COMPLETE and evaluate(sim,"halves").success',
     'data_dir':str(D)}
for part,rng in (('train','20000-20029'),('val','30000-30004')):
    rows=[]
    for f in sorted((D/('demos' if part=='train' else 'val_demos')).glob('seed_*.json')):
        r=json.loads(f.read_text());npz=f.with_suffix('.npz')
        rows.append({'seed':r['seed'],'kept':r['kept'],'failure_reason':r['failure_reason'],'sim_seconds':round(r['sim_seconds'],2),
                     'wall_seconds':round(r['wall_seconds'],1),'frames':r['n_frames'],'skills':r['skills'],'recoveries':r['recoveries'],
                     'eval_success':r['eval']['success'],'config_sha256':r['config_sha256'],'git_commit':r['git_commit'],
                     'npz_sha256':hashlib.sha256(npz.read_bytes()).hexdigest() if r['kept'] else None})
    out[part]={'seed_range':rng,'attempts':len(rows),'kept':sum(x['kept'] for x in rows),'frames_kept':sum(x['frames'] for x in rows if x['kept']),'demos':rows}
p=ROOT/'evidence/v3/dp_preview/demos_manifest.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(out,indent=1)+'\n')
print(p,{k:(out[k]['attempts'],out[k]['kept']) for k in ('train','val')})
