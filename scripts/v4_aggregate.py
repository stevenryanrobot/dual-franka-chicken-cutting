"""Round-2 aggregate (v4; PREREGISTRATION_r2 §5, BOSS_BRIEF_v4 §B/§C).

Reads   <r2>/<S1|S2|S3>/<method>/<kind|instruction>/seed_<seed>/result.json      (round 2, default evidence/v4/formal)
        <r2>/G/<A|B|C>/<scene>/seed_<seed>/result.json                         (ablation G round 2)
        <r1>/... the same layout for round 1 (default evidence/v3/formal): ONLY the AG / G-C valid trials (no API_ERROR)
        are shown, in a separate column "AG round 1 (gpt-6-astra, superseded skills)", never pooled with round 2.
Writes  <out>/summary.json, summary.md, groups.csv, failures.csv, verify_confusion.csv, posthoc_confusion.csv,
        completion.csv, mean_force_cache.json                                     (default evidence/v4/aggregate)

  PYTHONPATH=src .venv/bin/python scripts/v4_aggregate.py [--r2 evidence/v4/formal] [--r1 evidence/v3/formal] [--out evidence/v4/aggregate]

Numbers are computed only from result.json (and timeseries.csv.gz for the mean knife force during knife-tissue
contact); no trial is filtered or dropped. Every cell states n and the preregistered expected size E (round-2 trial
lists minus the committed scene-build exclusions); cells with n < E are "in progress"; AG / G-C cells of round 2
with no trial are "pending (API credit)". API_ERROR trials are failures (prereg) and are also listed separately.
"""
import argparse,csv,gzip,json,math,sys,time
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'));sys.path.insert(0,str(REPO/'scripts'))
from v3_aggregate import wilson,get,reason_key,stats,peak_force,posthoc_cell,summarise as summarise_v3

CORE=('SM','DPstate','DPimage','AG')
PENDING='pending (API credit)'
R1COL='AG round 1 (gpt-6-astra, superseded skills)'
TARGET_CUTS={'halves':1,'I1_three_pieces':2,'I2_cut_at_third':1,'I3_trim_tip_then_halve':2}

# ------------------------------------------------------------------ loading
def load(root):
    """All trial dirs <root>/<suite>/<method>/<cell>/seed_* (G: suite 'G', method = group)."""
    rows=[];prog=[];root=Path(root)
    if not root.exists():return rows,prog
    for p in sorted(root.glob('*/*/*/seed_*')):
        rel=p.relative_to(root)
        if p.name.endswith('.tmp') or not (p/'result.json').exists():prog.append(str(rel));continue
        try:r=json.loads((p/'result.json').read_text())
        except Exception as e:prog.append(f'{rel} (unreadable: {e})');continue
        r['_suite'],r['_method'],r['_cell']=rel.parts[:3];r['_path']=str(rel);r['_dir']=str(p)
        rows.append(r)
    return rows,prog

def expected_r2(repo=REPO):
    """Preregistered round-2 cell sizes: formal_trials(…, 2) / g_trials(2) minus the committed scene-build exclusions."""
    from dualcut.v3.scenarios import formal_trials
    from dualcut.v3.ablation import g_trials
    from dualcut.v3.rounds import excluded
    try:EX=excluded(repo,2)
    except SystemExit:EX=set()
    e=Counter()
    for s in ('S1','S2','S3'):
        for m in CORE:
            for t in formal_trials(s,m,2):
                if (s,t['kind'],t['seed']) in EX:continue
                e[f"{s}/{m}/{t['kind']}"]+=1;e[f'{s}/{m}/ALL']+=1
    nr=not_run_budget(repo)
    for t in g_trials(2):
        if ('G',t['scene'],t['seed']) in EX:continue
        # DEVIATIONS_r2 R2-D2 (fixed before any round-2 GPT call): group C = first 5 preregistered seeds per scene;
        # trials listed in AG_R2_NOT_RUN_BUDGET.md are "not run (budget)": not failures, not in E / n.
        if t['group']=='C' and (t['seed']-73010)%100>=5:continue
        if f"G/{t['group']}/{t['scene']}/seed_{t['seed']}" in nr:continue
        e[f"G/{t['group']}/{t['scene']}"]+=1;e[f"G/{t['group']}/ALL"]+=1
    for s in ('S1','S2','S3'):
        for m in CORE:
            for t in formal_trials(s,m,2):
                if f"{s}/{m}/{t['kind']}/seed_{t['seed']}" in nr:
                    e[f"{s}/{m}/{t['kind']}"]-=1;e[f'{s}/{m}/ALL']-=1
    return dict(e),sorted(EX)

def not_run_budget(repo=REPO):
    """Trial paths listed in evidence/v4/formal/AG_R2_NOT_RUN_BUDGET.md (R2-D2), e.g. 'G/C/G_offset/seed_73314'."""
    f=Path(repo)/'evidence/v4/formal/AG_R2_NOT_RUN_BUDGET.md'
    if not f.exists():return set()
    return {l[2:].strip() for l in f.read_text().splitlines() if l.startswith('- ') and '/seed_' in l and ' ' not in l[2:].strip()}

def not_run_count(key,repo=REPO):
    p=key.split('/');nr=not_run_budget(repo)
    return sum(1 for t in nr if t.split('/')[:2]==p[:2] and (p[2]=='ALL' or t.split('/')[2]==p[2]))

# ------------------------------------------------------------------ per-trial extras
def mean_contact_force(d,cache):
    """Mean right-wrist force norm while |material_force_z| > 0.05 N (same contact definition as the evaluator / v3
    ablation summary), from timeseries.csv.gz; cached by (path, mtime, size)."""
    p=Path(d)/'timeseries.csv.gz'
    if not p.exists():p=Path(d)/'timeseries.csv'
    if not p.exists():return None
    st=p.stat();key=f'{p}|{int(st.st_mtime)}|{st.st_size}'
    if key in cache:return cache[key]
    op=gzip.open if p.suffix=='.gz' else open
    s=0.;n=0
    with op(p,'rt') as f:
        rd=csv.reader(f);h=next(rd);im=h.index('material_force_z');iF=h.index('force_norm')
        for row in rd:
            try:
                if abs(float(row[im]))>.05:s+=float(row[iF]);n+=1
            except (ValueError,IndexError):pass
    v=s/n if n else None;cache[key]=v;return v

def cut_strokes(r):
    return sum(1 for s in (r.get('skills') or []) if s.get('skill')=='cut') if r.get('skills') is not None else None

def extra_strokes(r):
    """Cut-skill executions beyond the instruction's number of cuts (re-cut passes after a NOT-separated verify, and
    repeated strokes after a recovery). DP has no skills -> None."""
    n=cut_strokes(r)
    if n is None or r.get('dp'):return None
    return max(0,n-TARGET_CUTS.get(r.get('instruction_id') or 'halves',1))

def verify_cells(r):
    """Method's own verify decisions vs the oracle at that moment (verify_log: decision vs graph_truth_separated;
    the truth is logged for offline analysis only, never a method input)."""
    out=[]
    for v in r.get('verify_log') or []:
        d=v.get('decision');o=v.get('graph_truth_separated')
        if d is None or o is None:out.append('UNDETERMINED');continue
        out.append(('TP' if d else 'FN') if o else ('FP' if d else 'TN'))
    return out

def summarise(rs,cache):
    s=summarise_v3(rs)
    mf=[mean_contact_force(r['_dir'],cache) for r in rs]
    s['mean_knife_contact_force_N']=stats(mf)
    xs=[extra_strokes(r) for r in rs]
    s['extra_cut_strokes']={'total':int(sum(x for x in xs if x is not None)),'trials_with':int(sum(1 for x in xs if x)),
                            'n':int(sum(x is not None for x in xs))}
    vc=Counter(c for r in rs for c in verify_cells(r));det=sum(vc[c] for c in ('TP','FN','FP','TN'))
    s['verify_vs_oracle']={'confusion':{c:vc.get(c,0) for c in ('TP','FN','FP','TN','UNDETERMINED')},'determined':det,
                           'agreement':(vc['TP']+vc['TN'])/det if det else None,'unit':'verify calls'}
    s['seeds']=sorted(int(r['seed']) for r in rs)
    s['git_commits']=dict(Counter(str(r.get('git_commit'))[:7] for r in rs))
    return s

# ------------------------------------------------------------------ formatting
def pct(x):return '–' if x is None else f'{100*x:.0f}%'
def rate(s,valid=False):
    if valid:k,n,(lo,hi)=s['valid_successes'],s['valid_n'],s['valid_wilson95']
    else:k,n,(lo,hi)=s['successes'],s['n'],s['wilson95']
    return '–' if not n else f'{k}/{n} [{100*lo:.0f}, {100*hi:.0f}]'
def q(s,f='{:.1f}'):return '–' if not s.get('n') else (f+' ['+f+'–'+f+']').format(s['median'],s['q1'],s['q3'])
def cm(c):return f"{c['TP']}/{c['FN']}/{c['FP']}/{c['TN']}"+(f" (+{c['UNDETERMINED']} und.)" if c.get('UNDETERMINED') else '')
def reasons(s,k=3):return ', '.join(f'{a}×{b}' for a,b in list(s['failure_reasons'].items())[:k]) or '–'

def cell_r2(groups,expected,key,method):
    """Round-2 cell text: k/n [Wilson] (+ in progress / pending)."""
    v=groups.get(key);E=expected.get(key)
    if v is None or not v['n']:
        return PENDING if method in ('AG','C') else ('not run yet'+(f' (0/{E})' if E else ''))
    t=rate(v)
    if v.get('api_error_trials'):t+=f"; valid {rate(v,True)}; API_ERROR {v['api_error_trials']}"
    if E and v['n']<E:t+=f' (in progress {v["n"]}/{E})'
    m=not_run_count(key)
    if m:t+=f' (+{m} not run (budget))'
    return t

def cell_r1(groups1,key):
    v=groups1.get(key)
    if v is None or not v['n']:return '–'
    if not v['valid_n']:return f"no valid trial (API_ERROR {v['api_error_trials']})"
    return rate(v,True)+(f" (valid only; {v['api_error_trials']} API_ERROR excluded)" if v['api_error_trials'] else '')

# ------------------------------------------------------------------ main
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--r2',default=str(REPO/'evidence/v4/formal'));ap.add_argument('--r1',default=str(REPO/'evidence/v3/formal'))
    ap.add_argument('--out',default=str(REPO/'evidence/v4/aggregate'));a=ap.parse_args()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    cf=out/'mean_force_cache.json';cache=json.loads(cf.read_text()) if cf.exists() else {}
    rows,prog=load(a.r2);rows1,_=load(a.r1)
    rows1=[r for r in rows1 if r['_method'] in ('AG','C')]           # round 1: only the AG / G-C column is shown
    expected,EX=expected_r2()
    def group(rs):
        by=defaultdict(list)
        for r in rs:by[f"{r['_suite']}/{r['_method']}/{r['_cell']}"].append(r);by[f"{r['_suite']}/{r['_method']}/ALL"].append(r)
        return {k:summarise(v,cache) for k,v in sorted(by.items())}
    G2=group(rows);G1=group(rows1)
    # add-on DP variants (e.g. DPimage_pert, v4_w3): expected = the DPimage cell sizes for S1/S2 (prereg r2 §10: "at least S1 + S2"), S3 if present
    for m in sorted({r['_method'] for r in rows if r['_suite'] in ('S1','S2','S3') and r['_method'] not in CORE}):
        for k,E in list(expected.items()):
            su,mm,c=k.split('/')
            if mm=='DPimage' and (su in ('S1','S2') or any(r['_method']==m and r['_suite']==su for r in rows)):expected[f'{su}/{m}/{c}']=E
    for k,v in G2.items():v['expected']=expected.get(k);v['complete']=None if v['expected'] is None else v['n']>=v['expected']
    cf.write_text(json.dumps(cache)+'\n')
    methods=list(CORE)+sorted({r['_method'] for r in rows if r['_suite']!='G' and r['_method'] not in CORE})   # e.g. DP add-on variants
    # Fisher exact (two-sided), descriptive reference only (prereg §5)
    from scipy.stats import fisher_exact
    def fisher(k1,n1,k2,n2):
        if not n1 or not n2:return None
        return float(fisher_exact([[k1,n1-k1],[k2,n2-k2]])[1])
    comps=[]
    for su in ('S1','S2'):
        for m1,m2 in (('SM','DPstate'),('SM','DPimage'),('AG','SM'),('AG','DPstate'),('AG','DPimage')):
            v1=G2.get(f'{su}/{m1}/ALL');v2=G2.get(f'{su}/{m2}/ALL')
            if v1 and v2 and v1['n'] and v2['n']:
                comps.append({'suite':su,'a':m1,'b':m2,'a_k':v1['successes'],'a_n':v1['n'],'b_k':v2['successes'],'b_n':v2['n'],
                              'fisher_p_two_sided':fisher(v1['successes'],v1['n'],v2['successes'],v2['n'])})
    for sc in ('ALL','G_nominal','G_resist_low','G_resist_high','G_offset'):
        for g1,g2 in (('A','B'),('C','B')):
            v1=G2.get(f'G/{g1}/{sc}');v2=G2.get(f'G/{g2}/{sc}')
            if v1 and v2 and v1['n'] and v2['n']:
                comps.append({'suite':'G/'+sc,'a':g1,'b':g2,'a_k':v1['successes'],'a_n':v1['n'],'b_k':v2['successes'],'b_n':v2['n'],
                              'fisher_p_two_sided':fisher(v1['successes'],v1['n'],v2['successes'],v2['n'])})
    # make_tables.py (paper) compatibility: 'groups', 's3_capability', 'trials_found' as in v3_aggregate; 'expected' nested {suite: {method: N}}
    s3cap={}
    for k,v in G2.items():
        su,m,c=k.split('/')
        if su!='S3' or c=='ALL':continue
        s3cap.setdefault(c,{})[m]={'successes':v['successes'],'n':v['n'],'api_error_trials':v['api_error_trials'],'valid_n':v['valid_n'],
                                   'note':({'SM':'needs new rules','DPstate':'needs new demonstrations','DPimage':'needs new demonstrations'}.get(m) if v['successes']==0 else None)}
    nested={}
    for k,E in expected.items():
        su,m,c=k.split('/')
        if c=='ALL':nested.setdefault(su,{})[m]=E
    res={'generated':time.strftime('%F %T %Z'),'round':2,'r2_root':a.r2,'r1_root':a.r1,'trials_found':len(rows),'in_progress_or_unreadable':prog,
         'excluded_not_buildable':[list(x) for x in EX],'expected':nested,'expected_cells':expected,'groups':G2,'s3_capability':s3cap,
         'groups_r1_ag_only':G1,'fisher':comps,
         'notes':{'success':'evaluator success AND no method failure (result.json "success"); API_ERROR = failure (prereg), valid-trial rate also given',
                  'wilson95':'Wilson score interval, z=1.96','extra_cut_strokes':'cut-skill executions beyond the instruction\'s number of cuts (SM/AG/G only)',
                  'verify_vs_oracle':'method\'s own verify decision vs oracle graph separation at that moment, per verify call',
                  'posthoc':'evaluator-side vision_probe after the method vs oracle (S1/S2/G), per trial',
                  'mean_knife_contact_force':'mean right-wrist force norm while |material_force_z| > 0.05 N (timeseries, 100 Hz)',
                  'round1':'round-1 AG / G-C valid trials (no API_ERROR) only; different (superseded) skill code; never pooled with round 2'}}
    (out/'summary.json').write_text(json.dumps(res,indent=1,ensure_ascii=False,default=float)+'\n')

    # ---------------- CSVs
    cols=['round','group','n','expected','successes','wilson_lo','wilson_hi','api_error_trials','valid_n','valid_successes',
          'cut_err_mm_median','peak_knife_N_median','peak_knife_N_max','mean_knife_contact_N_median','hold_mean_N_median','hold_std_N_median',
          'sim_s_median','task_s_median','recoveries_total','extra_cut_strokes_total','extra_strips_total',
          'verify_TP','verify_FN','verify_FP','verify_TN','verify_agreement','posthoc_TP','posthoc_FN','posthoc_FP','posthoc_TN','posthoc_UND','posthoc_agreement',
          'gpt_calls_median','gpt_latency_frac_median','dp_latency_ms_mean_median','dp_latency_ms_p95_max','failure_reasons']
    with (out/'groups.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(cols)
        for rnd,GG in ((2,G2),(1,G1)):
            for k,v in GG.items():
                c=v['posthoc']['confusion'];vc=v['verify_vs_oracle']['confusion'];g=v.get('gpt',{});d=v.get('dp',{})
                w.writerow([rnd,k,v['n'],v.get('expected'),v['successes'],*v['wilson95'],v['api_error_trials'],v['valid_n'],v['valid_successes'],
                            get(v,'cut_error_mm','median'),get(v,'peak_knife_force_N','median'),get(v,'peak_knife_force_N','max'),
                            get(v,'mean_knife_contact_force_N','median'),get(v,'hold_force_mean_N','median'),get(v,'hold_force_std_N','median'),
                            get(v,'sim_seconds','median'),get(v,'task_seconds','median'),v['recoveries_total'],v['extra_cut_strokes']['total'],v['extra_strips_total'],
                            vc['TP'],vc['FN'],vc['FP'],vc['TN'],v['verify_vs_oracle']['agreement'],c['TP'],c['FN'],c['FP'],c['TN'],c['UNDETERMINED'],v['posthoc']['agreement'],
                            get(g,'calls','median'),get(g,'latency_frac_of_task','median'),get(d,'latency_ms_mean','median'),get(d,'latency_ms_p95','max'),
                            '; '.join(f'{a}×{b}' for a,b in v['failure_reasons'].items())])
    with (out/'failures.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['path','suite','method','cell','seed','failure_category','failure_reason','valid_pieces','extra_strips','cut_errors_mm','posthoc'])
        for r in rows:
            if r.get('success'):continue
            w.writerow([r['_path'],r['_suite'],r['_method'],r['_cell'],r.get('seed'),reason_key(r.get('failure_reason')),r.get('failure_reason'),
                        get(r,'eval','valid_pieces'),get(r,'eval','extra_strips'),
                        ' '.join(f"{1000*c['error_m']:.1f}" for c in (get(r,'eval','cuts',default=[]) or []) if c.get('error_m') is not None),posthoc_cell(r)])
    with (out/'verify_confusion.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['path','method','verify_index','t','decision','oracle_separated','cell'])
        for r in rows:
            for i,v in enumerate(r.get('verify_log') or []):
                w.writerow([r['_path'],r['_method'],i,v.get('t'),v.get('decision'),v.get('graph_truth_separated'),verify_cells({'verify_log':[v]})[0]])
    with (out/'posthoc_confusion.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['path','method','oracle_separated','posthoc_status','vision_separated','cell'])
        for r in rows:
            p=r.get('posthoc_probe') or {}
            w.writerow([r['_path'],r['_method'],get(r,'eval','graph_separated_2x15'),p.get('status'),p.get('vision_separated'),posthoc_cell(r)])
    with (out/'completion.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['cell','expected','completed'])
        for k,E in sorted(expected.items()):w.writerow([k,E,G2.get(k,{}).get('n',0)])

    # ---------------- Markdown
    now=time.strftime('%Y-%m-%d %H:%M %Z')
    done_non_gpt=sum(G2.get(k,{}).get('n',0) for k in expected if k.endswith('/ALL') and k.split('/')[1] not in ('AG','C'))
    exp_non_gpt=sum(E for k,E in expected.items() if k.endswith('/ALL') and k.split('/')[1] not in ('AG','C'))
    L=[f'# Round-2 results summary (auto-generated by scripts/v4_aggregate.py, {now})','',
       f'- round-2 data: `{a.r2}` — completed trials **{len(rows)}**; in progress / unreadable: {len(prog)}; non-GPT preregistered trials done: **{done_non_gpt}/{exp_non_gpt}**.',
       f'- excluded before any method ran (scene cannot be built; PREREGISTRATION_r2, D3 precedent, all methods): {", ".join("/".join(map(str,x)) for x in EX) or "none"}.',
       '- success: k/n [Wilson 95 %]; n = completed trials, E = preregistered cell size; n < E → "in progress"; nothing is extrapolated.',
       f'- AG / ablation C of round 2 with no trial: "{PENDING}" (OpenAI credit was 0 when round 2 started; no mock / other model substitutes).',
       f'- "{R1COL}": round-1 (v3-prereg-r1) AG trials with a GPT decision (API_ERROR excluded), run with the round-1 skill code; shown separately, never pooled with round 2. Round-1 I3 used the round-1 I3 criterion.',
       '- medians [IQR]; peak knife force = right-wrist force norm at 100 Hz (step-convergence peak check failed in v2: no conclusions from small peak differences); mean knife force = mean force norm during knife–tissue contact.','']
    def mcol(m):return m if m in CORE else f'{m} (add-on variant)'
    # S1 / S2 overview
    for su in ('S1','S2'):
        cells=sorted({k.split('/')[2] for k in list(expected)+list(G2) if k.startswith(su+'/') and not k.endswith('/ALL')})
        if not cells:continue
        L+=[f'## {su} — success per cell (round 2)','','| cell | '+' | '.join(mcol(m) for m in methods)+f' | {R1COL} |','|---|'+'---|'*(len(methods)+1)]
        for c in cells+['ALL']:
            L.append(f"| {'**all**' if c=='ALL' else c} | "+' | '.join(cell_r2(G2,expected,f'{su}/{m}/{c}',m) for m in methods)+f" | {cell_r1(G1,f'{su}/AG/{c}')} |")
        L+=['',f'### {su} — details per method (round 2, all cells pooled)','',
            '| method | n/E | success [95 %] | failure reasons | cut error mm | peak knife N | mean knife contact N | hold mean / std N | sim time s | recoveries | extra cut strokes (trials) | extra strips | own verify vs oracle TP/FN/FP/TN (agreement) | post-hoc probe TP/FN/FP/TN (agreement) |',
            '|'+'---|'*14]
        for m in methods:
            v=G2.get(f'{su}/{m}/ALL')
            if not v:L.append(f'| {mcol(m)} | 0/{expected.get(f"{su}/{m}/ALL","–")} | {PENDING if m=="AG" else "not run yet"} |'+' |'*11);continue
            vv=v['verify_vs_oracle'];ph=v['posthoc']
            L.append(f"| {mcol(m)} | {v['n']}/{v.get('expected') or '–'} | {rate(v)} | {reasons(v)} | {q(v['cut_error_mm'])} | {q(v['peak_knife_force_N'],'{:.2f}')} | "
                     f"{q(v['mean_knife_contact_force_N'],'{:.2f}')} | {get(v,'hold_force_mean_N','median',default=float('nan')):.2f} / {get(v,'hold_force_std_N','median',default=float('nan')):.3f} | "
                     f"{q(v['sim_seconds'])} | {v['recoveries_total']} | {v['extra_cut_strokes']['total']} ({v['extra_cut_strokes']['trials_with']}) | {v['extra_strips_total']} | "
                     f"{'–' if not vv['determined'] else cm(vv['confusion'])+' ('+pct(vv['agreement'])+')'} | {cm(ph['confusion'])} ({pct(ph['agreement'])}) |")
        L.append('')
    # S3
    s3cells=sorted({k.split('/')[2] for k in list(expected)+list(G2) if k.startswith('S3/') and not k.endswith('/ALL')})
    if s3cells:
        L+=['## S3 — capability table (round 2; not averaged into success rates)','','| instruction | '+' | '.join(mcol(m) for m in methods)+f' | {R1COL} |','|---|'+'---|'*(len(methods)+1)]
        for c in s3cells:
            L.append(f'| {c} | '+' | '.join(cell_r2(G2,expected,f'S3/{m}/{c}',m) for m in methods)+f" | {cell_r1(G1,f'S3/AG/{c}')} |")
        L+=['','| S3 method | cut error mm (all cuts) | failure reasons | extra cut strokes (trials) | extra strips |','|---|---|---|---|---|']
        for m in methods:
            v=G2.get(f'S3/{m}/ALL')
            if v:L.append(f"| {mcol(m)} | {q(v['cut_error_mm'])} | {reasons(v,4)} | {v['extra_cut_strokes']['total']} ({v['extra_cut_strokes']['trials_with']}) | {v['extra_strips_total']} |")
        L.append('')
    # G
    if any(k.startswith('G/') for k in expected):
        L+=['## Ablation G (round 2): A fixed feed / B admittance = SM / C GPT + admittance = AG','',
            '| scene | A | B | C | C round 1 (gpt-6-astra, superseded skills; valid only) |','|---|---|---|---|---|']
        for sc in ('G_nominal','G_resist_low','G_resist_high','G_offset','ALL'):
            L.append(f"| {'**all**' if sc=='ALL' else sc} | "+' | '.join(cell_r2(G2,expected,f'G/{g}/{sc}',g) for g in ('A','B','C'))+f" | {cell_r1(G1,f'G/C/{sc}')} |")
        L+=['','| group | scene | n/E | success | overload ABORT (KNIFE/HOLD_OVERLOAD) | other failures | peak knife N median / max | mean knife contact N | sim time s |','|'+'---|'*9]
        for g in ('A','B','C'):
            for sc in ('ALL','G_nominal','G_resist_low','G_resist_high','G_offset'):
                v=G2.get(f'G/{g}/{sc}')
                if not v:continue
                ov=sum(n for k,n in v['failure_reasons'].items() if k in ('KNIFE_OVERLOAD','HOLD_OVERLOAD'))
                oth=', '.join(f'{k}×{n}' for k,n in v['failure_reasons'].items() if k not in ('KNIFE_OVERLOAD','HOLD_OVERLOAD')) or '–'
                pk=v['peak_knife_force_N'];pkt='–' if not pk.get('n') else '%.2f / %.2f'%(pk['median'],pk['max'])
                L.append(f"| {g} | {sc} | {v['n']}/{v.get('expected') or '–'} | {rate(v)} | {ov} | {oth} | "
                         f"{pkt} | {q(v['mean_knife_contact_force_N'],'{:.2f}')} | {q(v['sim_seconds'])} |")
        L.append('')
    # Fisher
    if comps:
        L+=['## Pairwise success-rate differences (Fisher exact, two-sided; descriptive reference only, no multiplicity correction)','',
            '| suite | a | b | a k/n | b k/n | p |','|---|---|---|---|---|---|']
        for c in comps:L.append(f"| {c['suite']} | {c['a']} | {c['b']} | {c['a_k']}/{c['a_n']} | {c['b_k']}/{c['b_n']} | {c['fisher_p_two_sided']:.3g} |")
        L.append('')
    # GPT / DP overhead
    agk=[k for k in G2 if k.split('/')[1] in ('AG','C') and k.endswith('/ALL') and G2[k].get('gpt')]
    if agk:
        L+=['## GPT overhead (round 2, valid trials)','','| cell | trials | calls/task | GPT wait s/task | wait share | tokens in/cached/out | cost USD | illegal | API_ERROR trials |','|'+'---|'*9]
        for k in agk:
            g=G2[k]['gpt']
            L.append(f"| {k} | {g['trials']} | {q(g['calls'],'{:.0f}')} | {q(g['latency_s_total'])} | {pct(get(g,'latency_frac_of_task','median'))} | "
                     f"{g['input_tokens_total']}/{g['cached_tokens_total']}/{g['output_tokens_total']} | {g['cost_usd_total']:.3f} | {g['illegal_choices_total']} | {g['api_error_trials']} |")
        L.append('')
    dpk=[k for k in G2 if k.endswith('/ALL') and G2[k].get('dp')]
    if dpk:
        L+=['## DP inference (round 2)','','| cell | trials | latency ms mean (median [IQR]) | p95 ms (max) | achievable Hz (median) | ended by |','|'+'---|'*6]
        for k in dpk:
            d=G2[k]['dp']
            L.append(f"| {k} | {d['trials']} | {q(d['latency_ms_mean'])} | {get(d,'latency_ms_p95','max',default=float('nan')):.1f} | {get(d,'inference_hz','median',default=float('nan')):.1f} | {d['ended_by']} |")
        L.append('')
    # completion
    L+=['## Completion (round 2)','','| cell | completed / expected |','|---|---|']
    for k,E in sorted(expected.items()):
        if k.endswith('/ALL'):
            n=G2.get(k,{}).get('n',0)
            m=not_run_count(k)
            L.append(f"| {k[:-4]} | {n}/{E}{'' if n>=E else (' — '+PENDING if k.split('/')[1] in ('AG','C') and n==0 else ' — in progress')}{f' (+{m} not run (budget); group C planned 5 seeds/scene, R2-D2)' if m else (' (group C: 5 seeds/scene, R2-D2)' if k.startswith('G/C/') else '')} |")
    L.append('')
    commits=Counter(str(r.get('git_commit'))[:7] for r in rows)
    if commits:L+=['Code commits of round-2 trials: '+', '.join(f'`{c}`×{n}' for c,n in commits.most_common()),'']
    if prog:L+=['## Trial directories in progress / unreadable','']+[f'- `{t}`' for t in prog]+['']
    (out/'summary.md').write_text('\n'.join(L)+'\n')
    print(f'r2 trials={len(rows)} in_progress={len(prog)} non-GPT {done_non_gpt}/{exp_non_gpt} -> {out}')

if __name__=='__main__':main()
