"""v4_w2: before/after table of the scripted dev episodes and the I1 replays (markdown to stdout)."""
import json,glob,os,re
from pathlib import Path
D=Path.home()/'Documents/chicken_cutting/data_v4/dev/v4_w2'
TUNE=range(48000,48200);HOLD=range(48200,48400)
def load(f):
    r=json.load(open(f));e=r['eval']
    errs=[c['error_m'] for c in e['cuts']]
    geo=e['valid_pieces']==e['target_pieces'] and e['extra_strips']==0 and e['cut_position_ok']
    return {'success':r['success'],'fail':r['failure_reason'],'geo':geo,'errs':[None if x is None else 1000*x for x in errs],
            'mass':e['mass_fractions'],'verify':[v.get('decision', v.get('separated')) for v in r.get('verify_log',[])]}
rows={}
for f in sorted(glob.glob(str(D/'S3_*_script_seed*/result.json'))):
    m=re.match(r'S3_(.+)_script_seed(\d+)(_\w+)$',Path(f).parent.name);task,seed,tag=m.group(1),int(m.group(2)),m.group(3)
    rows.setdefault((task,tag),[]).append((seed,load(f)))
def fmt(x):return '-' if x is None else f'{x:.1f}'
print('| instruction | variant | seed set | N | success | cut geometry OK (pieces+strips+8 mm) | cut errors mm (cut1 / cut2): median, max | failures |')
print('|---|---|---|---|---|---|---|---|')
for (task,tag),L in sorted(rows.items()):
    for name,rng in (('tuning 48000-199',TUNE),('held-out 48200-399',HOLD)):
        S=[r for s,r in L if s in rng]
        if not S:continue
        nc=max(len(r['errs']) for r in S);es=[]
        for k in range(nc):
            v=sorted(r['errs'][k] for r in S if len(r['errs'])>k and r['errs'][k] is not None)
            es.append(f"{fmt(v[len(v)//2]) if v else '-'}, {fmt(v[-1]) if v else '-'}")
        fails={}
        for r in S:
            if not r['success']:fails[r['fail']]=fails.get(r['fail'],0)+1
        print(f"| {task} | {tag[1:]} | {name} | {len(S)} | {sum(r['success'] for r in S)}/{len(S)} | {sum(r['geo'] for r in S)}/{len(S)} | {' / '.join(es)} | {', '.join(f'{k}×{v}' for k,v in fails.items()) or '-'} |")
print()
print('Per episode:')
for (task,tag),L in sorted(rows.items()):
    for s,r in sorted(L):
        print(f"- {task}{tag} {s}: {'OK' if r['success'] else r['fail']}; geometry {'OK' if r['geo'] else 'bad'}; errors {[fmt(x) for x in r['errs']]} mm; mass {[round(100*x,1) for x in r['mass']]} %")
