"""Aggregate v3 formal trial results (V3_DESIGN §3, §8.3, §8.4; BOSS_BRIEF_v3 D).

Reads   <root>/<S1|S2|S3>/<method>/<kind|instruction>/seed_<seed>/result.json
Writes  <out>/summary.json, groups.csv, s3_capability.csv, failures.csv, posthoc_confusion.csv, summary.md

  .venv/bin/python scripts/v3_aggregate.py                       # evidence/v3/formal -> evidence/v3/aggregate
  .venv/bin/python scripts/v3_aggregate.py --root X --out Y      # any tree with the same layout

Never assumes all trials are finished: every table states n (completed trials
found); directories still ending in .tmp are counted as in progress. Expected
counts per cell can be given with --expected (JSON {"S1/SM/normal": 30, ...}).
Numbers are computed only from the result.json files (no filtering, no
dropping of failed trials).
"""
import argparse,csv,json,math,os,re,sys,time
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
METHODS=('AG','SM','DPstate','DPimage')
S3_NOTE={'SM':'needs new rules','DPstate':'needs new demonstrations','DPimage':'needs new demonstrations'}

def wilson(k,n,z=1.959964):
    if n==0:return (None,None)
    p=k/n;d=1+z*z/n;c=(p+z*z/(2*n))/d;h=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/d
    return (max(0.,c-h),min(1.,c+h))

def get(d,*path,default=None):
    for k in path:
        if not isinstance(d,dict) or k not in d or d[k] is None:return default
        d=d[k]
    return d

def reason_key(r):
    """Normalised failure category: text before ':' / ';' (e.g. 'KNIFE_OVERLOAD', 'END_FLAG')."""
    if r is None:return None
    return re.split(r'[:;]',str(r),1)[0].strip() or str(r)

def load(root):
    rows=[];tmp=[]
    for p in sorted(Path(root).glob('*/*/*/seed_*')):
        if p.name.endswith('.tmp'):tmp.append(str(p.relative_to(root)));continue
        f=p/'result.json'
        if not f.exists():tmp.append(str(p.relative_to(root)));continue
        try:r=json.loads(f.read_text())
        except Exception as e:tmp.append(f'{p.relative_to(root)} (unreadable: {e})');continue
        suite,method,group=p.relative_to(root).parts[:3]
        r['_suite'],r['_method'],r['_group'],r['_path']=suite,method,group,str(p.relative_to(root))
        rows.append(r)
    return rows,tmp

def stats(v):
    v=np.array([x for x in v if x is not None and np.isfinite(x)],float)
    if not len(v):return {'n':0}
    q1,med,q3=np.percentile(v,[25,50,75])
    return {'n':int(len(v)),'median':float(med),'q1':float(q1),'q3':float(q3),'mean':float(v.mean()),'max':float(v.max()),'min':float(v.min())}

def peak_force(r):
    return get(r,'force_metrics','peak_knife_force_norm_N_100Hz',default=get(r,'peak_knife_force_N'))

def posthoc_cell(r):
    p=r.get('posthoc_probe');o=get(r,'eval','graph_separated_2x15')
    if not p:return 'MISSING'
    if p.get('status')=='SKIPPED':return 'SKIPPED'
    if p.get('status')!='OK' or p.get('vision_separated') is None:return 'UNDETERMINED'
    v=bool(p['vision_separated']);return ('TP' if v else 'FN') if o else ('FP' if v else 'TN')

def summarise(rs):
    n=len(rs);k=sum(bool(r.get('success')) for r in rs);lo,hi=wilson(k,n)
    errs=[1000*c['error_m'] for r in rs for c in (get(r,'eval','cuts',default=[]) or []) if c.get('error_m') is not None]
    fails=Counter(reason_key(r.get('failure_reason')) for r in rs if not r.get('success'))
    strips=[get(r,'eval','extra_strips',default=0) for r in rs]
    cm=Counter(posthoc_cell(r) for r in rs)
    ok=cm['TP']+cm['TN']+cm['FP']+cm['FN']
    na=sum(reason_key(r.get('failure_reason'))=='API_ERROR' for r in rs);nv=n-na;kv=sum(bool(r.get('success')) for r in rs if reason_key(r.get('failure_reason'))!='API_ERROR')
    out={'n':n,'successes':k,'success_rate':k/n if n else None,'wilson95':[lo,hi],
         # DEVIATIONS D1: API_ERROR (OpenAI account out of credits) trials are failures as preregistered; also report the valid-trial rate
         'api_error_trials':int(na),'valid_n':int(nv),'valid_successes':int(kv),'valid_success_rate':kv/nv if nv else None,'valid_wilson95':list(wilson(kv,nv)) if nv else [None,None],
         'cut_error_mm':stats(errs),'peak_knife_force_N':stats([peak_force(r) for r in rs]),
         'hold_force_mean_N':stats([r.get('hold_force_mean_N') for r in rs]),'hold_force_std_N':stats([r.get('hold_force_std_N') for r in rs]),
         'sim_seconds':stats([r.get('sim_seconds') for r in rs]),'task_seconds':stats([r.get('task_seconds',r.get('sim_seconds')) for r in rs]),
         'sim_seconds_success':stats([r.get('sim_seconds') for r in rs if r.get('success')]),
         'recoveries_total':int(sum(r.get('recoveries') or 0 for r in rs)),'trials_with_recovery':int(sum((r.get('recoveries') or 0)>0 for r in rs)),
         'failure_reasons':dict(fails.most_common()),'extra_strips_total':int(sum(strips)),'trials_with_extra_strips':int(sum(s>0 for s in strips)),
         'posthoc':{'confusion':{c:cm.get(c,0) for c in ('TP','FN','FP','TN','UNDETERMINED','SKIPPED','MISSING')},
                    'determined':ok,'agreement':(cm['TP']+cm['TN'])/ok if ok else None},
         'method_verify_vs_oracle':Counter(f"{bool(r.get('method_verified'))}/{bool(get(r,'eval','graph_separated_2x15'))}" for r in rs if r.get('method_verified') is not None)}
    out['method_verify_vs_oracle']=dict(out['method_verify_vs_oracle'])
    ag_all=[r for r in rs if r.get('gpt')]
    ag=[r for r in ag_all if reason_key(r.get('failure_reason'))!='API_ERROR']   # D1: call/latency/cost stats over valid trials only
    if ag_all:
        g=lambda k:[get(r,'gpt',k) for r in ag]
        out['gpt']={'trials':len(ag),'note':'stats over valid trials (no API_ERROR); API_ERROR trials counted separately (DEVIATIONS D1)','calls':stats(g('calls')),'calls_total':int(sum(x or 0 for x in g('calls'))),
                    'latency_s_total':stats(g('latency_s_total')),'latency_frac_of_task':stats(g('latency_frac_of_task')),
                    'input_tokens_total':int(sum(x or 0 for x in g('input_tokens'))),'cached_tokens_total':int(sum(x or 0 for x in g('cached_tokens'))),
                    'output_tokens_total':int(sum(x or 0 for x in g('output_tokens'))),'cost_usd_total':float(sum(x or 0 for x in g('cost_usd_est'))),
                    'cost_usd_per_task':stats(g('cost_usd_est')),'illegal_choices_total':int(sum(x or 0 for x in g('illegal_choices'))),
                    'api_errors_total':int(sum(x or 0 for x in g('api_errors'))),
                    'api_error_trials':int(len(ag_all)-len(ag)),
                    'models':dict(Counter(get(r,'gpt','model') for r in ag_all))}
    dp=[r for r in rs if r.get('dp')]
    if dp:
        d=lambda k:[get(r,'dp',k) for r in dp]
        out['dp']={'trials':len(dp),'inference_hz':stats(d('inference_hz')),'latency_ms_mean':stats(d('latency_ms_mean')),
                   'latency_ms_p95':stats(d('latency_ms_p95')),'policy_steps':stats(d('steps')),
                   'ended_by':dict(Counter(r.get('ended_by',get(r,'dp','ended_by')) for r in dp))}
    return out

def auto_expected():
    sys.path.insert(0,str(ROOT/'src'));from dualcut.v3.scenarios import formal_trials
    e=Counter()
    for s in ('S1','S2','S3'):
        for m in METHODS:
            for t in formal_trials(s,m):
                if s=='S1' and t.get('seed')==70007:continue   # DEVIATIONS D3: scene cannot be built, excluded for every method
                e[f"{s}/{m}/{t['kind']}"]+=1;e[f'{s}/{m}/ALL']+=1
    return dict(e)

def fmt_rate(s):
    if not s['n']:return '–'
    lo,hi=s['wilson95'];return f"{s['successes']}/{s['n']} ({100*s['success_rate']:.0f}%, [{100*lo:.0f}, {100*hi:.0f}])"
def fmt_valid(s):
    if not s['n']:return '–'
    if not s.get('api_error_trials'):return 'same'
    if not s['valid_n']:return f"no valid trial (+{s['api_error_trials']} API_ERROR)"
    lo,hi=s['valid_wilson95'];return f"{s['valid_successes']}/{s['valid_n']} ({100*s['valid_success_rate']:.0f}%, [{100*lo:.0f}, {100*hi:.0f}]) +{s['api_error_trials']} API_ERROR"
def fmt_q(s,f='{:.1f}'):
    return '–' if not s.get('n') else (f+' ['+f+'–'+f+']').format(s['median'],s['q1'],s['q3'])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',default=str(ROOT/'evidence/v3/formal'));ap.add_argument('--out',default=str(ROOT/'evidence/v3/aggregate'))
    ap.add_argument('--expected',default=None,help='JSON file {"S1/SM/normal": 30, ...}, or "auto" = dualcut.v3.scenarios.formal_trials')
    a=ap.parse_args();root=Path(a.root);out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    rows,tmp=load(root);expected=auto_expected() if a.expected=='auto' else (json.loads(Path(a.expected).read_text()) if a.expected else {})
    by=defaultdict(list)
    for r in rows:
        by[(r['_suite'],r['_method'],r['_group'])].append(r);by[(r['_suite'],r['_method'],'ALL')].append(r)
    groups={f'{s}/{m}/{g}':summarise(v) for (s,m,g),v in sorted(by.items())}
    for key,v in groups.items():
        v['expected']=expected.get(key);v['complete']=None if v['expected'] is None else v['n']>=v['expected']
    # S3 capability table (not pooled into success-rate means)
    s3={}
    for (s,m,g),v in by.items():
        if s!='S3' or g=='ALL':continue
        k=sum(bool(r.get('success')) for r in v);na=sum(reason_key(r.get('failure_reason'))=='API_ERROR' for r in v)
        s3.setdefault(g,{})[m]={'successes':k,'n':len(v),'api_error_trials':int(na),'valid_n':len(v)-int(na),
            'note':(S3_NOTE.get(m) if k==0 else None)}
    res={'root':str(root),'trials_found':len(rows),'in_progress_or_unreadable':tmp,'groups':groups,'s3_capability':s3,
         'notes':{'success':'evaluator success AND no method failure (result.json "success")',
                  'wilson95':'Wilson score interval, z=1.96','peak_knife_force':'force_metrics.peak_knife_force_norm_N_100Hz (sim.rows, 100 Hz) for every method',
                  'cut_error_mm':'per cut |median y of broken links - target| (evaluator), all trials with a cut',
                  'posthoc':'posthoc_probe.vision_separated vs eval.graph_separated_2x15; UNDETERMINED/SKIPPED/MISSING listed separately, agreement over determined only',
                  's3':'S3 capability table is reported separately and not averaged into S1/S2 success rates'}}
    (out/'summary.json').write_text(json.dumps(res,indent=1,ensure_ascii=False,default=float)+'\n')
    # CSVs
    cols=['group','n','expected','successes','success_rate','wilson_lo','wilson_hi','cut_err_mm_median','cut_err_mm_q1','cut_err_mm_q3',
          'peak_knife_N_median','peak_knife_N_max','hold_mean_N_median','hold_std_N_median','sim_s_median','task_s_median','recoveries_total',
          'extra_strips_total','posthoc_TP','posthoc_FN','posthoc_FP','posthoc_TN','posthoc_UND','posthoc_agreement',
          'gpt_calls_median','gpt_latency_s_median','gpt_latency_frac_median','gpt_cost_usd_total','gpt_illegal_total','gpt_api_error_trials',
          'dp_latency_ms_mean_median','dp_latency_ms_p95_max','top_failure_reasons']
    with (out/'groups.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(cols)
        for key,v in groups.items():
            c=v['posthoc']['confusion'];g=v.get('gpt',{});d=v.get('dp',{})
            w.writerow([key,v['n'],v['expected'],v['successes'],v['success_rate'],*v['wilson95'],
                        v['cut_error_mm'].get('median'),v['cut_error_mm'].get('q1'),v['cut_error_mm'].get('q3'),
                        v['peak_knife_force_N'].get('median'),v['peak_knife_force_N'].get('max'),v['hold_force_mean_N'].get('median'),v['hold_force_std_N'].get('median'),
                        v['sim_seconds'].get('median'),v['task_seconds'].get('median'),v['recoveries_total'],v['extra_strips_total'],
                        c['TP'],c['FN'],c['FP'],c['TN'],c['UNDETERMINED'],v['posthoc']['agreement'],
                        get(g,'calls','median'),get(g,'latency_s_total','median'),get(g,'latency_frac_of_task','median'),g.get('cost_usd_total'),
                        g.get('illegal_choices_total'),g.get('api_error_trials'),get(d,'latency_ms_mean','median'),get(d,'latency_ms_p95','max'),
                        '; '.join(f'{k}×{n}' for k,n in v['failure_reasons'].items())])
    with (out/'failures.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['path','suite','method','group','seed','failure_category','failure_reason','valid_pieces','extra_strips','broken_links','posthoc'])
        for r in rows:
            if r.get('success'):continue
            w.writerow([r['_path'],r['_suite'],r['_method'],r['_group'],r.get('seed'),reason_key(r.get('failure_reason')),r.get('failure_reason'),
                        get(r,'eval','valid_pieces'),get(r,'eval','extra_strips'),get(r,'eval','broken_links_total'),posthoc_cell(r)])
    with (out/'posthoc_confusion.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['path','method','oracle_separated','posthoc_status','vision_separated','cell','reason'])
        for r in rows:
            p=r.get('posthoc_probe') or {}
            w.writerow([r['_path'],r['_method'],get(r,'eval','graph_separated_2x15'),p.get('status'),p.get('vision_separated'),posthoc_cell(r),p.get('reason')])
    with (out/'s3_capability.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['instruction']+list(METHODS))
        for ins,d in sorted(s3.items()):
            w.writerow([ins]+[('–' if m not in d else f"{d[m]['successes']}/{d[m]['n']}"+(f" (valid {d[m]['successes']}/{d[m]['valid_n']}, {d[m]['api_error_trials']} API_ERROR)" if d[m].get('api_error_trials') else '')+(f" ({d[m]['note']})" if d[m]['note'] else '')) for m in METHODS])
    # Markdown
    L=[f'# v3 results summary (auto-generated by scripts/v3_aggregate.py, {time.strftime("%Y-%m-%d %H:%M %Z")})','',f'- data: `{root}`; completed trials: **{len(rows)}**; in progress / unreadable: {len(tmp)}',
       '- success rate: k/n (%, Wilson 95% interval); n = completed trials found, "/E" = preregistered cell size when known; cut error and peak force: median [IQR]; peak knife force = right-wrist force norm logged at 100 Hz.','- cells with n < expected are **in progress**; nothing is extrapolated.',
       '- API_ERROR = the OpenAI account ran out of credits (HTTP 429 insufficient_quota from 02:21:45 EST); these trials count as failures as preregistered, and the valid-trial rate (k/(n − API_ERROR), Wilson recomputed) is given next to it (DEVIATIONS D1). S1 seed 70007 cannot be built and is excluded for every method (D3), so S1 expects 29 per method.','']
    for suite in ('S1','S2'):
        keys=[k for k in groups if k.startswith(suite+'/')]
        if not keys:continue
        L+=[f'## {suite}','','| method | group | n | success [95% CI] (API_ERROR = failure, prereg) | valid trials only (DEVIATIONS D1) | cut error mm | peak knife force N | hold force mean/std N | sim time s | task time s | recoveries | extra strips | post-hoc agreement (TP/FN/FP/TN/UND) | main failure reasons |',
            '|'+'---|'*14]
        for m in METHODS:
            for k in sorted(x for x in keys if x.split('/')[1]==m):
                v=groups[k];c=v['posthoc']['confusion'];ag=v['posthoc']['agreement']
                L.append(f"| {m} | {k.split('/')[2]} | {v['n']}{'' if v['expected'] is None else '/'+str(v['expected'])} | {fmt_rate(v)} | {fmt_valid(v)} | {fmt_q(v['cut_error_mm'])} | {fmt_q(v['peak_knife_force_N'],'{:.2f}')} | "
                         f"{get(v,'hold_force_mean_N','median',default=float('nan')):.2f} / {get(v,'hold_force_std_N','median',default=float('nan')):.3f} | {fmt_q(v['sim_seconds'])} | {fmt_q(v['task_seconds'])} | "
                         f"{v['recoveries_total']} | {v['extra_strips_total']} | {'–' if ag is None else f'{100*ag:.0f}%'} ({c['TP']}/{c['FN']}/{c['FP']}/{c['TN']}/{c['UNDETERMINED']}) | "
                         f"{', '.join(f'{a}×{b}' for a,b in list(v['failure_reasons'].items())[:3]) or '–'} |")
        L.append('')
    if s3:
        L+=['## S3 capability table (not averaged into success rates)','','| instruction | '+' | '.join(METHODS)+' |','|---|'+'---|'*len(METHODS)]
        for ins,d in sorted(s3.items()):
            L.append(f'| {ins} | '+' | '.join(('–' if m not in d else f"{d[m]['successes']}/{d[m]['n']}"+(f" (valid {d[m]['successes']}/{d[m]['valid_n']}, {d[m]['api_error_trials']} API_ERROR)" if d[m].get('api_error_trials') else '')+(f" ({d[m]['note']})" if d[m]['note'] else '')) for m in METHODS)+' |')
        L.append('')
    agk=[k for k in groups if k.split('/')[1]=='AG' and k.endswith('/ALL')]
    if agk:
        L+=['## Agentic: GPT call overhead','','| suite | trials | calls/task median | GPT wait s/task median | wait share of task time (median) | tokens input/cached/output (total) | cost USD (total) | illegal choices | API_ERROR trials |','|'+'---|'*9]
        for k in agk:
            g=groups[k]['gpt']
            L.append(f"| {k.split('/')[0]} | {g['trials']} | {fmt_q(g['calls'],'{:.0f}')} | {fmt_q(g['latency_s_total'])} | {100*get(g,'latency_frac_of_task','median',default=float('nan')):.0f}% | "
                     f"{g['input_tokens_total']}/{g['cached_tokens_total']}/{g['output_tokens_total']} | {g['cost_usd_total']:.3f} | {g['illegal_choices_total']} | {g['api_error_trials']} |")
        L.append('')
    dpk=[k for k in groups if k.split('/')[1].startswith('DP') and k.endswith('/ALL')]
    if dpk:
        L+=['## DP: inference overhead','','| group | trials | latency ms mean (median [IQR]) | p95 ms (max) | achievable inference Hz (median) | ended by |','|'+'---|'*6]
        for k in dpk:
            d=groups[k]['dp']
            L.append(f"| {k} | {d['trials']} | {fmt_q(d['latency_ms_mean'])} | {get(d,'latency_ms_p95','max',default=float('nan')):.1f} | {get(d,'inference_hz','median',default=float('nan')):.1f} | {d['ended_by']} |")
        L.append('')
    if tmp:L+=['## Trial directories in progress / unreadable','']+[f'- `{t}`' for t in tmp]+['']
    (out/'summary.md').write_text('\n'.join(L)+'\n')
    print(f'trials={len(rows)} in_progress={len(tmp)} -> {out}')

if __name__=='__main__':main()
