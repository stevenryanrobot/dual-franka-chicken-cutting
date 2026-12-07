"""Summarise v4_w6 dev runs: per (kind, variant) success / N, failure reasons, recoveries; paired seeds only."""
import json,sys,collections
from pathlib import Path
root=Path(sys.argv[1]);vs=sys.argv[2].split(',')
R=collections.defaultdict(dict)
for v in vs:
    for f in (root/v).glob('*/seed_*/result.json'):
        r=json.loads(f.read_text());R[(f.parent.parent.name,r['seed'])][v]=r
kinds=sorted({k for k,_ in R})
print('| kind | seeds (paired) | '+' | '.join(f'{v} success' for v in vs)+' | '+' | '.join(f'{v} failures' for v in vs)+' | '+' | '.join(f'{v} recoveries' for v in vs)+' |')
print('|'+'---|'*(2+3*len(vs)))
for k in kinds:
    seeds=sorted(s for (kk,s),d in R.items() if kk==k and all(v in d for v in vs))
    if not seeds:continue
    row=[k,f'{seeds[0]}–{seeds[-1]} (n={len(seeds)})']
    row+=[f"{sum(R[(k,s)][v]['success'] for s in seeds)}/{len(seeds)}" for v in vs]
    for v in vs:
        c=collections.Counter(R[(k,s)][v]['failure_reason'] for s in seeds if not R[(k,s)][v]['success'])
        row.append(', '.join(f'{a}×{b}' for a,b in c.items()) or '—')
    row+=[str(sum(R[(k,s)][v]['recoveries'] for s in seeds)) for v in vs]
    print('| '+' | '.join(row)+' |')
