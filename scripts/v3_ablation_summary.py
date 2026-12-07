"""Ablation G summary (facts only): evidence/v3/formal/G/SUMMARY.md + summary.json.

  .venv/bin/python scripts/v3_ablation_summary.py [--root evidence/v3/formal/G]

Per cell (group x scene) and per group over all scenes: n, successes (+ Wilson 95%), overload
ABORTs (KNIFE_OVERLOAD / HOLD_OVERLOAD), other failure reasons, peak knife force (100 Hz, median
and max), mean knife force during knife-tissue contact (|material_force_z| > 0.05 N, mean of the
right-wrist force norm; computed here from timeseries.csv.gz), completion time (sim s; C also sim +
GPT wait), GPT calls (C). Cells not finished are marked "in progress (n/10)".
"""
import argparse,csv,gzip,json,math,time
from pathlib import Path
import numpy as np
REPO=Path(__file__).resolve().parents[1]
import sys;sys.path.insert(0,str(REPO/'src'))
from dualcut.v3.ablation import G_SCENES,G_GROUPS,G_N
OVERLOAD=('KNIFE_OVERLOAD','HOLD_OVERLOAD')
LABEL={'A':'A fixed feed (rule)','B':'B admittance (rule) = SM','C':'C admittance (GPT) = AG'}

def wilson(k,n,z=1.959963985):
    if n==0:return (None,None)
    p=k/n;d=1+z*z/n;c=p+z*z/(2*n);h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))
    return ((c-h)/d,(c+h)/d)

def mean_contact_force(d):
    p=d/'timeseries.csv.gz'
    if not p.exists():p=d/'timeseries.csv'
    if not p.exists():return None
    op=gzip.open if p.suffix=='.gz' else open
    with op(p,'rt') as f:
        v=[float(r['force_norm']) for r in csv.DictReader(f) if abs(float(r['material_force_z']))>.05]
    return float(np.mean(v)) if v else None

def trial(d):
    r=json.loads((d/'result.json').read_text())
    fr=r.get('failure_reason') or ''
    return {'seed':r['seed'],'success':bool(r['success']),'failure_reason':r.get('failure_reason'),
            'overload':fr.split(':')[0] in OVERLOAD,'peak_N':r.get('peak_knife_force_N'),'mean_contact_N':mean_contact_force(d),
            'sim_s':r.get('sim_seconds'),'task_s':r.get('task_seconds',r.get('sim_seconds')),
            'gpt_calls':(r.get('gpt') or {}).get('calls'),'gpt_model':(r.get('gpt') or {}).get('model'),'gpt_latency_s':(r.get('gpt') or {}).get('latency_s_total'),
            'recoveries':r.get('recoveries'),'cuts':sum(1 for s in r.get('skills',[]) if s.get('skill')=='cut' and s.get('status')=='OK'),
            'posthoc':(r.get('posthoc_probe') or {}).get('status'),'git_commit':r.get('git_commit')}

def stats(T_all):
    # API_ERROR trials (OpenAI credit exhausted from 02:21:45, boss DECISION 02:40) are kept and counted, but are not in
    # the success denominator.
    api=[t for t in T_all if (t['failure_reason'] or '').split(':')[0]=='API_ERROR'];T=[t for t in T_all if t not in api]
    n=len(T);k=sum(t['success'] for t in T);lo,hi=wilson(k,n)
    def med(key):
        v=[t[key] for t in T if t[key] is not None];return float(np.median(v)) if v else None
    def mean(key):
        v=[t[key] for t in T if t[key] is not None];return float(np.mean(v)) if v else None
    reasons={}
    for t in T:
        if not t['success']:reasons[t['failure_reason'] or 'EVAL_FAILED']=reasons.get(t['failure_reason'] or 'EVAL_FAILED',0)+1
    return {'n':n,'api_errors':len(api),'api_error_seeds':[t['seed'] for t in api],'n_with_results':len(T_all),'successes':k,'wilson95':[lo,hi],'overload_aborts':sum(t['overload'] for t in T),'failure_reasons':reasons,
            'peak_knife_N_median':med('peak_N'),'peak_knife_N_max':max([t['peak_N'] for t in T if t['peak_N'] is not None],default=None),
            'mean_contact_knife_N_mean':mean('mean_contact_N'),'sim_s_median':med('sim_s'),'task_s_median':med('task_s'),
            'recoveries_total':sum(t['recoveries'] or 0 for t in T),'cut_strokes_mean':mean('cuts'),
            'gpt_calls_total':sum(t['gpt_calls'] or 0 for t in T) if any(t['gpt_calls'] for t in T) else None,
            'seeds':[t['seed'] for t in T]}

def f(x,d=2):return '–' if x is None else f'{x:.{d}f}'

def r2c_tag(g,s,n):
    """Round-2 group-C cell tag under R2-D2 (5 seeds per scene; not-run (budget) trials listed separately)."""
    f=REPO/'evidence/v4/formal/AG_R2_NOT_RUN_BUDGET.md'
    nr=[l[2:].strip() for l in f.read_text().splitlines() if l.startswith('- G/C/')] if f.exists() else []
    m=sum(1 for t in nr if s=='ALL' or t.split('/')[2]==s)
    return f" ({n} run of {5*(len(G_SCENES) if s=='ALL' else 1)} planned, R2-D2{f'; +{m} not run (budget)' if m else ''})"

def main():
    a=argparse.ArgumentParser();a.add_argument('--root',default=None);a.add_argument('--round',type=int,default=1,help='test round (2: v4 round 2, evidence/v4/formal/G)');a=a.parse_args()
    if a.root is None:a.root=str(REPO/('evidence/v3/formal/G' if a.round==1 else 'evidence/v4/formal/G'))
    root=Path(a.root);cells={};allT={}
    for g in G_GROUPS:
        for s in G_SCENES:
            T=[trial(d) for d in sorted((root/g/s).glob('seed_*')) if (d/'result.json').exists() and not d.name.endswith('.tmp')]
            cells[(g,s)]=T;allT.setdefault(g,[]).extend(T)
    S={'created':time.strftime('%F %T %Z'),'root':str(root.relative_to(REPO)) if root.is_relative_to(REPO) else str(root),
       'cells':{f'{g}/{s}':{**stats(T),'trials':[t for t in T if (t['failure_reason'] or '').split(':')[0]!='API_ERROR'],'api_error_trials':[t for t in T if (t['failure_reason'] or '').split(':')[0]=='API_ERROR']} for (g,s),T in cells.items()},'groups':{g:stats(T) for g,T in allT.items()}}
    commits=sorted({t['git_commit'] for T in cells.values() for t in T});S['git_commits']=commits
    (root/'summary.json').write_text(json.dumps(S,indent=2)+'\n')
    L=[f'# Ablation G — summary (facts only; generated {S["created"]} by scripts/v3_ablation_summary.py)','',
       'Groups: A = rule flow + fixed feed (calibrated, `evidence/v3/calibration/fixed_feed/fixed_feed.json`); '
       'B = rule flow + force-feedback admittance (= SM); C = GPT skill scheduling ('+(', '.join(sorted({t['gpt_model'] for T in cells.values() for t in T if t['gpt_model']})) or '–')+') + same admittance (= AG). '
       +('Scenes and seeds: `evidence/v3/PREREGISTRATION.md` (G). ' if a.round==1 else 'Scenes and seeds: `evidence/v4/PREREGISTRATION_r2.md` (G, round 2: scene k seeds 73010+100k … +9). ')+'Success = unified evaluator (oracle graph) and no method failure.','',
       'Mean contact force = mean right-wrist force norm over samples with knife-tissue contact (|material_force_z| > 0.05 N). '
       'Peak force: v2 step-convergence of the peak-force term failed (21.6 % > 15 %) — small peak differences are not evidence.','',
       ('n = valid trials (success denominator). API_ERROR = trials whose GPT requests failed: the OpenAI account credit was exhausted '
       'from 02:21:45 EST (HTTP 429 insufficient_quota); per the boss DECISION of 02:40 they are kept and listed, not counted in n, and no '
       'further group-C trials were run. Cells with n < 10 are marked in progress / stopped.' if a.round==1 else
       'Round 2 (v4): n = valid trials (success denominator); API_ERROR trials, if any, are listed separately (prereg r2). Group C (GPT) '
       'runs only when OpenAI credit is available: cells without any C trial are "pending (API credit)". Budget rule DEVIATIONS_r2 R2-D2 '
       '(fixed before any round-2 GPT call): group C runs only the first 5 preregistered seeds per scene (73010+100k … +4) under a USD 20 '
       'cap; trials listed in evidence/v4/formal/AG_R2_NOT_RUN_BUDGET.md are "not run (budget)" — not failures, not in n.'),'',
       f'Code commits: {", ".join(c or "?" for c in commits) or "–"}','',
       '| Group | Scene | n | API_ERROR (excl.) | Success | Wilson 95% | Overload ABORT | Other failures | Peak knife F median / max (N) | Mean contact F (N) | Sim time median (s) | Task time median (s) | GPT calls |',
       '|---|---|---:|---:|---:|---|---:|---|---|---:|---:|---:|---:|']
    for g in G_GROUPS:
        for s in list(G_SCENES)+['ALL']:
            st=S['groups'][g] if s=='ALL' else S['cells'][f'{g}/{s}']
            n=st['n'];tag='' if s=='ALL' or n>=G_N else ((f' (stopped: {n}/{G_N}, GPT credit exhausted)' if a.round==1 else (' (pending (API credit))' if n==0 else r2c_tag(g,s,n))) if g=='C' else f' (in progress {n}/{G_N})')
            if a.round==2 and g=='C' and s=='ALL' and n:tag=r2c_tag(g,s,n)
            other={k:v for k,v in st['failure_reasons'].items() if k.split(':')[0] not in OVERLOAD}
            w=st['wilson95'];L.append(f"| {LABEL[g] if s=='G_nominal' else g} | {'**all scenes**' if s=='ALL' else s}{tag} | {n} | {st['api_errors']} | {st['successes']}/{n} | "
                 f"{'–' if w[0] is None else f'{w[0]:.2f}–{w[1]:.2f}'} | {st['overload_aborts']} | "
                 f"{', '.join(f'{k} ×{v}' for k,v in other.items()) or '–'} | {f(st['peak_knife_N_median'])} / {f(st['peak_knife_N_max'])} | "
                 f"{f(st['mean_contact_knife_N_mean'])} | {f(st['sim_s_median'],1)} | {f(st['task_s_median'],1)} | {st['gpt_calls_total'] if st['gpt_calls_total'] is not None else '–'} |")
    L+=['','Per-trial values: `summary.json` (cells.*.trials). Failed trials are all kept.','']
    (root/'SUMMARY.md').write_text('\n'.join(L)+'\n');print('\n'.join(L))

if __name__=='__main__':main()
