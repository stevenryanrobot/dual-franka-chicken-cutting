"""v4 DP selection (evidence/v3/dp/SELECTION_RULE.md, unchanged) over the v3 candidates (validation
rollouts already run with identical src - git diff 6249a4d..756abc8 -- src is empty) plus the new v4
candidates. Written 2026-12-07 00:20, before any v4 validation rollout result existed.

Rule: most validation successes (seeds 30500-30519, 20 scenes) -> [v4 BRIEF: a new variant must be
strictly better on validation to replace the v3 pick; on equal successes the v3 candidate is kept]
-> lower validation denoising loss -> earlier.
  .venv/bin/python scripts/v4_dp_select.py --state DPstate_V3 --image DPimage_V2c [--extra DPimage_P2]
"""
import argparse,json,hashlib
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];EV4=ROOT/'evidence/v4/dp'
EV3=Path.home()/'Documents/chicken_cutting/dual_franka_cutting/evidence/v3/dp'
V3RUNS={'DPstate':['DPstate_V0','DPstate_V1'],'DPimage':['DPimage_V0','DPimage_V2']}

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()

def rows_of(path,new,cands=('best','last')):
    v=json.loads(Path(path).read_text());out=[]
    for c in v['candidates']:
        if c['name'] not in cands:continue
        if c['n_trials']!=20:print(f"SKIP {v['run']} {c['tag']}: {c['n_trials']}/20 trials (not finished -> not a candidate)");continue
        out.append({'run':v['run'],'round':'v4' if new else 'v3','candidate':c['name'],'iter':c['iter'],'file':c['file'],
                    'successes':c['successes'],'n':20,'val_denoise_loss':c['val_denoise_loss']})
    return out

def pick(rows):
    return sorted(rows,key=lambda r:(-r['successes'],r['round']=='v4',r['val_denoise_loss'],r['run'],r['iter']))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--state',nargs='*',default=[]);ap.add_argument('--image',nargs='*',default=[])
    ap.add_argument('--extra',nargs='*',default=[],help='additional (labelled) variants: selected among their own candidates only')
    a=ap.parse_args();out={};md=['# DP selection, round 2 (v4) — mechanical application of evidence/v3/dp/SELECTION_RULE.md (scripts/v4_dp_select.py)','',
        f"Generated {datetime.now().strftime('%Y-%m-%d %H:%M')} EST. Validation rollouts: seeds 30500–30519 (20 scenes), candidates best + last. "
        "v3 candidates take part with their v3 validation results (identical code). On equal validation successes the v3 candidate is kept (v4 BRIEF).",'']
    for method,new in (('DPstate',a.state),('DPimage',a.image)):
        rows=[r for run in V3RUNS[method] for r in rows_of(EV3/'val_rollouts'/f'{run}.json',False)]
        rows+=[r for run in new if (EV4/'val_rollouts'/f'{run}.json').exists() for r in rows_of(EV4/'val_rollouts'/f'{run}.json',True)]
        rows=pick(rows);s=rows[0];out[method]={**s,'sha256':sha(s['file']),'rule':'evidence/v3/dp/SELECTION_RULE.md + v4 tie rule','ranking':rows}
        md+=[f"## {method}: SELECTED {s['run']} {s['candidate']} @ {s['iter']} ({s['round']}; validation {s['successes']}/20, val denoising loss {s['val_denoise_loss']:.6f})",
             f"- checkpoint: `{s['file']}`",f"- sha256: `{out[method]['sha256']}`",'','| rank | run | round | candidate | iter | val successes /20 | val denoise loss |','|---:|---|---|---|---:|---:|---:|']
        md+=[f"| {i+1} | {r['run']} | {r['round']} | {r['candidate']} | {r['iter']} | {r['successes']} | {r['val_denoise_loss']:.6f} |" for i,r in enumerate(rows)]+['']
    for run in a.extra:
        p=EV4/'val_rollouts'/f'{run}.json'
        if not p.exists():md+=[f'## ADDITIONAL {run}: no validation result',''];continue
        rows=sorted(rows_of(p,True),key=lambda r:(-r['successes'],r['val_denoise_loss'],r['iter']))
        if not rows:md+=[f'## ADDITIONAL {run}: validation incomplete',''];continue
        s=rows[0];key=run.split('_')[0]+'_pert';out[key]={**s,'sha256':sha(s['file']),'additional':True,'ranking':rows}
        md+=[f"## ADDITIONAL variant (does not replace a main baseline) {run}: {s['candidate']} @ {s['iter']} (validation {s['successes']}/20)",
             f"- checkpoint: `{s['file']}`",f"- sha256: `{out[key]['sha256']}` (SELECTED.json key `{key}`)",'']+[f"- {r['candidate']} @ {r['iter']}: {r['successes']}/20, loss {r['val_denoise_loss']:.6f}" for r in rows]+['']
    (EV4/'SELECTED.json').write_text(json.dumps(out,indent=1)+'\n');(EV4/'SELECTED.md').write_text('\n'.join(md)+'\n');print('\n'.join(md))
