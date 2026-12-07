"""Per-seed slip detail (offline; simulator truth used only here): success, TISSUE_SLIP faults, recoveries,
true peak slip (node-mean displacement in the board plane from its pre-cut value; max over the episode, before the
first release), first TISSUE_SLIP fault time - push start (detection latency)."""
import json,sys,gzip,csv
import numpy as np
from pathlib import Path
root=Path(sys.argv[1]);vs=sys.argv[2].split(',');kinds=sys.argv[3].split(',')
print('| kind | seed | '+' | '.join(f'{v}: ok / TISSUE_SLIP faults / recov (faults) / true push slip mm / true in-cut self drift mm / first fault after push (type +s)' for v in vs)+' |')
print('|---|---|'+'---|'*len(vs))
for k in kinds:
    seeds=sorted({int(p.name[5:]) for v in vs for p in (root/v/k).glob('seed_*') if (p/'result.json').exists()})
    for s in seeds:
        cells=[]
        for v in vs:
            d=root/v/k/f'seed_{s}'
            if not (d/'result.json').exists():cells.append('—');continue
            r=json.loads((d/'result.json').read_text())
            rows=list(csv.DictReader(gzip.open(d/'timeseries.csv.gz','rt')))
            t=np.array([float(x['t']) for x in rows]);xy=np.array([[float(x['tissue_x']),float(x['tissue_y'])] for x in rows])
            ph=[x['phase'] for x in rows]
            i0=next((i for i,p in enumerate(ph) if p=='cut'),0)
            iend=next((i for i,p in enumerate(ph) if i>i0 and p in ('release',)),len(ph))
            ps=r['overrides'].get('dist_push_start')
            if ps is not None:
                a=min(int(np.searchsorted(t,ps)),len(t)-1);b=max(a+1,int(np.searchsorted(t,ps+1.5)));push=f"{1000*float(np.linalg.norm(xy[a:b]-xy[a],axis=1).max()):.1f}"
            else:push='–'
            # self drift: max displacement within any cut stroke, relative to the stroke start, while the push is not active
            drift=0.;i=0
            while i<len(ph):
                if ph[i]=='cut':
                    j=i
                    while j<len(ph) and ph[j]=='cut':j+=1
                    m=np.ones(j-i,bool)
                    if ps is not None:m&=~((t[i:j]>=ps-.1)&(t[i:j]<=ps+1.5))
                    ref=xy[i]
                    if ps is not None and t[i]<ps<t[j-1]:m[:]=t[i:j]<ps   # stroke containing the push: only before it
                    if m.any():drift=max(drift,1000*float(np.linalg.norm(xy[i:j][m]-ref,axis=1).max()))
                    i=j
                else:i+=1
            slips=[e for e in r['skills'] if e['status']=='FAILED' and e['detail'].startswith('TISSUE_SLIP')]
            faults=[e['detail'].split(':')[0] for e in r['skills'] if e['status']=='FAILED']
            ff=[e for e in r['skills'] if e['status']=='FAILED' and ps is not None and e['sim_time']>=ps]
            lat=(f"{ff[0]['detail'].split(':')[0]} +{ff[0]['sim_time']-ps:.2f}" if ff else 'no fault') if ps is not None else ('–' if not slips else f"SLIP @{slips[0]['sim_time']:.1f}s")
            cells.append(f"{'✓' if r['success'] else '✗ '+str(r['failure_reason'])} / {len(slips)} / {r['recoveries']} ({','.join(faults) or '-'}) / push {push} / drift {drift:.1f} / {lat}")
        print(f'| {k} | {s} | '+' | '.join(cells)+' |')
