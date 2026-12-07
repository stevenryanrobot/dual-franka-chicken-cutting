"""Confusion per variant over v4_probe_lab outputs. Label = graph truth (tissue.separated, i.e. 2 pieces >= 15 % mass) at the probe."""
import json,glob,sys,collections
files=sorted(glob.glob(sys.argv[1]+'/*.json'));files=[f for f in files if not f.endswith('cases.json')]
C=collections.defaultdict(collections.Counter);errs=collections.Counter();per=[]
for f in files:
    r=json.load(open(f))
    if r.get('no_verify'):continue
    for v,x in r['variants'].items():
        t=x.get('truth_pre',x['truth'])['separated'];d=x['decision']
        if d is None:C[v]['ERR']+=1;continue
        C[v][('TP' if d else 'FN') if t else ('FP' if d else 'TN')]+=1
    per.append((f.split('/')[-1][:-5],{v:(x['decision'],x.get('truth_pre',x['truth'])['separated'],round(x.get('truth_pre',x['truth'])['broken_fraction'],2),x['truth']['separated'],[round(1000*k,1) for k in x['info'].get('segment_kerf_m',[])],round(x['info'].get('follow_ratio',-1),3)) for v,x in r['variants'].items()}))
print('| variant | TP | FN | FP | TN | ERR |');print('|---|---|---|---|---|---|')
for v,c in C.items():print(f"| {v} | {c['TP']} | {c['FN']} | {c['FP']} | {c['TN']} | {c['ERR']} |")
if len(sys.argv)>2:
    for n,d in per:
        if any(not x[1] for x in d.values()) or any(x[0]!=x[1] for x in d.values()):
            print(n);[print('   ',v,x) for v,x in d.items()]
