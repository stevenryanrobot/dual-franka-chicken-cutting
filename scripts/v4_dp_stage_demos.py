"""Stage a training-demo directory of symlinks: all demos of --base dirs plus, from each --add DIR:LO,
the kept demos (seed_<s>.npz) of the CONTIGUOUS completed seed prefix LO, LO+1, ... (stops at the
first seed without a result json: a seed still being recorded at the cut-off and every later seed are
dropped whatever their outcome - no picking). Writes <out>/STAGE.json (counts, seeds, failures).
  python scripts/v4_dp_stage_demos.py --out DIR --base ~/.../data_v3/dp/demos --add ~/.../data_v4/dp/demos_extra:20213
"""
import argparse,json,os
from pathlib import Path
ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--base',nargs='*',default=[]);ap.add_argument('--add',nargs='*',default=[])
a=ap.parse_args();out=Path(os.path.expanduser(a.out));assert not out.exists(),f'{out} exists (stages are immutable)';out.mkdir(parents=True)
info={'base':{},'add':{}}
for b in a.base:
    b=Path(os.path.expanduser(b));fs=sorted(b.glob('seed_*.npz'))
    for f in fs:(out/f.name).symlink_to(f.resolve())
    info['base'][str(b)]=len(fs)
for spec in a.add:
    d,lo=spec.rsplit(':',1);d=Path(os.path.expanduser(d));s=int(lo);kept=[];failed=[]
    while (d/f'seed_{s}.json').exists():
        j=json.loads((d/f'seed_{s}.json').read_text())
        if j.get('kept') and (d/f'seed_{s}.npz').exists():
            assert not (out/f'seed_{s}.npz').exists();(out/f'seed_{s}.npz').symlink_to((d/f'seed_{s}.npz').resolve());kept.append(s)
        else:failed.append({'seed':s,'failure_reason':j.get('failure_reason'),'kind':j.get('overrides',{}).get('dist_push_start') and 'disturbed'})
        s+=1
    info['add'][str(d)]={'seed_lo':int(lo),'seed_hi_exclusive':s,'attempts':s-int(lo),'kept':len(kept),'kept_seeds':kept,'failed':failed}
(out/'STAGE.json').write_text(json.dumps(info,indent=1)+'\n');print(json.dumps({k:({kk:(vv if not isinstance(vv,dict) else {x:y for x,y in vv.items() if x not in ('kept_seeds','failed')}) for kk,vv in v.items()}) for k,v in info.items()},indent=1))
