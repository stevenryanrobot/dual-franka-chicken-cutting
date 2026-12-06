"""Quick facts table of the formal DP trials (cut_w3's v3_aggregate.py is the
authoritative aggregate). Writes evidence/v3/dp/FORMAL_SUMMARY.md and prints it.

  .venv/bin/python scripts/v3_dp_formal_summary.py
"""
import json,collections,math
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];F=ROOT/'evidence/v3/formal'

def wilson(k,n,z=1.96):
    if n==0:return (float('nan'),)*2
    p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (c-h,c+h)

def cat(r):
    e=r['eval']
    if r['success']:return 'success'
    if r['watchdog']:return 'watchdog:'+r['watchdog']
    if e['valid_pieces']<e['target_pieces']:return f"{r['ended_by']}: pieces {e['valid_pieces']}/{e['target_pieces']}"
    if e['extra_strips']:return f"{r['ended_by']}: extra strips"
    return f"{r['ended_by']}: cut position > 8 mm"

def main():
    md=['# DP formal trials — quick facts (round 1, PREREGISTRATION v3-prereg-r1)','',
        'Authoritative aggregate: `evidence/v3/aggregate/` (cut_w3). Failure category: success / watchdog / pieces short / extra strips / cut position.','']
    for suite in ('S1','S2','S3'):
        for m in ('DPstate','DPimage'):
            d=F/suite/m
            if not d.exists():continue
            rs=[json.loads(p.read_text()) for p in sorted(d.glob('*/seed_*/result.json'))]
            if not rs:continue
            k=sum(r['success'] for r in rs);n=len(rs);lo,hi=wilson(k,n)
            lat=np.array([r['dp']['latency_ms_mean'] for r in rs]);p95=np.array([r['dp']['latency_ms_p95'] for r in rs])
            md.append(f'## {suite} {m}: {k}/{n} success (Wilson 95% {lo:.2f}–{hi:.2f}); latency mean {lat.mean():.1f} ms (per-trial p95 median {np.median(p95):.1f} ms); '
                      f'sim time median {np.median([r["sim_seconds"] for r in rs]):.1f} s')
            md+=['','| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |','|---|---:|---:|---|---:|---|']
            cells=collections.defaultdict(list)
            for r in rs:cells[r['instruction_id'] or r['scenario_kind']].append(r)
            for c,L in cells.items():
                oc=collections.Counter(cat(r) for r in L)
                errs=[cc['error_m']*1000 for r in L for cc in r['eval']['cuts'] if cc['error_m'] is not None]
                ph=collections.Counter()
                for r in L:
                    p=r.get('posthoc_probe') or {}
                    if p.get('status')=='SKIPPED':ph['skipped']+=1
                    elif p.get('vision_separated') is None:ph['undetermined']+=1
                    else:ph['agree' if p['vision_separated']==r['eval']['graph_separated_2x15'] else 'disagree']+=1
                md.append(f"| {c} | {len(L)} | {sum(r['success'] for r in L)} | {', '.join(f'{a} {b}' for a,b in oc.most_common())} | "
                          f"{np.median(errs):.1f} | {', '.join(f'{a} {b}' for a,b in ph.items())} |" if errs else
                          f"| {c} | {len(L)} | {sum(r['success'] for r in L)} | {', '.join(f'{a} {b}' for a,b in oc.most_common())} | — | {', '.join(f'{a} {b}' for a,b in ph.items())} |")
            md.append('')
    (ROOT/'evidence/v3/dp/FORMAL_SUMMARY.md').write_text('\n'.join(md)+'\n');print('\n'.join(md))

if __name__=='__main__':main()
