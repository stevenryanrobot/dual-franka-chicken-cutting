"""v4: quick facts of the ROUND-2 formal DP trials (v4_w7's aggregate is authoritative).
Reads <main>/evidence/v4/formal/<S>/<DPstate|DPimage|DPimage_pert>/; writes evidence/v4/dp/FORMAL_SUMMARY_r2.md,
evidence/v4/dp/formal_success_r2_en.png. Adapted from scripts/v3_dp_formal_summary.py.
Also (post hoc, after the runs): signed S1 cut position vs the meat placement shift (cf. diag/DPSTATE_DIAGNOSIS.md).
  .venv/bin/python scripts/v4_dp_formal_summary.py
"""
import json,collections,math
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];F=Path.home()/'Documents/chicken_cutting/dual_franka_cutting/evidence/v4/formal'
METHODS=('DPstate','DPimage','DPimage_pert')
LAB={'DPstate':'DP-state (v3 V0 best@55k)','DPimage':'DP-image (V2c best@116k)','DPimage_pert':'DP-image + perturbed demos (ADDITIONAL, P2 last@40k)'}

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

def placement(seed,pj=.010,yj=.15):
    r=np.random.default_rng(int(seed));s=r.uniform(-pj,pj,2);y=r.uniform(-yj,yj);return float(s[0]),float(s[1]),float(y)

def main():
    md=['# DP formal trials — quick facts (ROUND 2, tag v4-prereg-r2)','',
        'Authoritative aggregate: v4_w7 (evidence/v4/aggregate). Failure category: success / watchdog / pieces short / extra strips / cut position.',
        'S1 seed 70112 is excluded for all methods (scene cannot be built; PREREGISTRATION_r2 §3.2), so S1 N = 29 per method. S3: DP has no instruction input. DPimage_pert is an ADDITIONAL variant (does not replace DP-image).','']
    for suite in ('S1','S2','S3'):
        for m in METHODS:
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
    md+=['## S1 cut position vs meat placement (post hoc; shift reconstructed from the scene seed as in diag/)','','| method | n cut | corr(cut pos, shift_y) | slope | errors > 8 mm | of those with \\|shift_y\\| > 6 mm |','|---|---:|---:|---:|---:|---:|']
    for m in METHODS:
        rs=[json.loads(p.read_text()) for p in sorted((F/'S1'/m).glob('*/seed_*/result.json'))]
        pts=[(placement(r['seed'])[1]*1e3,r['eval']['cuts'][0]['median_y_m']*1e3) for r in rs if r['eval']['cuts'][0]['median_y_m'] is not None]
        if len(pts)<3:continue
        a=np.array(pts);sl=np.polyfit(a[:,0],a[:,1],1)[0]
        md.append(f"| {m} | {len(a)} | {np.corrcoef(a[:,0],a[:,1])[0,1]:.2f} | {sl:.2f} | {int(np.sum(np.abs(a[:,1])>8))} | {int(np.sum((np.abs(a[:,1])>8)&(np.abs(a[:,0])>6)))} |")
    md+=['',f"Round-2 S1 scenes with |shift_y| > 8 mm: {sum(abs(placement(s)[1])>.008 for s in range(70100,70130) if s!=70112)}/29; > 6 mm: {sum(abs(placement(s)[1])>.006 for s in range(70100,70130) if s!=70112)}/29.",'']
    (ROOT/'evidence/v4/dp/FORMAL_SUMMARY_r2.md').write_text('\n'.join(md)+'\n');print('\n'.join(md))

def figure():
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    plt.rcParams['font.sans-serif']=['Noto Sans CJK SC','DejaVu Sans']
    cols=[];data={}
    for suite in ('S1','S2','S3'):
        for m in METHODS:
            for p in sorted((F/suite/m).glob('*/seed_*/result.json')):
                r=json.loads(p.read_text());c=f"{suite}\n{r['instruction_id'] or r['scenario_kind']}"
                if c not in cols:cols.append(c)
                k,n=data.get((m,c),(0,0));data[(m,c)]=(k+r['success'],n+1)
    fig,ax=plt.subplots(figsize=(max(9,1.1*len(cols)),4.2));x=np.arange(len(cols));w=.27
    for j,(m,col) in enumerate((('DPstate','tab:blue'),('DPimage','tab:orange'),('DPimage_pert','tab:green'))):
        lab=LAB[m]
        rate=[data.get((m,c),(0,0)) for c in cols]
        ax.bar(x+(j-1)*w,[k/n if n else 0 for k,n in rate],w,color=col,label=lab)
        for i,(k,n) in enumerate(rate):ax.text(x[i]+(j-1)*w,(k/n if n else 0)+.02,f'{k}/{n}',ha='center',fontsize=6)
    ax.set_xticks(x);import textwrap;ax.set_xticklabels([c.split('\n')[0]+'\n'+textwrap.fill(c.split('\n')[1].replace('_',' '),13) for c in cols],fontsize=7);ax.set_ylim(0,1.12);ax.set_ylabel('success rate')
    ax.set_title('Diffusion Policy, formal round 2 (S1 N=29: seed 70112 unbuildable)');ax.legend(fontsize=8,loc='upper right')
    fig.tight_layout();fig.savefig(ROOT/'evidence/v4/dp/formal_success_r2_en.png',dpi=130);plt.close(fig)

if __name__=='__main__':main();figure()
