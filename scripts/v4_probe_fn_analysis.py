"""v4 A1: offline analysis of vision_probe decisions in v3 results (verify_log
carries graph_truth_separated for offline evaluation only)."""
import json,glob,os,sys,collections
root=sys.argv[1] if len(sys.argv)>1 else 'evidence/v3'
rows=[]
for f in glob.glob(f'{root}/**/result.json',recursive=True):
    try:r=json.load(open(f))
    except Exception:continue
    for i,v in enumerate(r.get('verify_log') or []):
        if v.get('mode')!='vision_probe':continue
        rows.append({'file':os.path.relpath(f,root),'method':r.get('method'),'scen':r.get('scenario_kind'),'instr':r.get('instruction_id'),
                     'k':i,'dec':v['decision'],'truth':v['graph_truth_separated'],'bf':v.get('graph_truth_broken_fraction'),
                     'pad':v.get('pad_dy_m'),'follow':v.get('follow_ratio'),'kerf':v.get('segment_kerf_m'),'minkerf':v.get('min_kerf_m'),
                     'success':r.get('success'),'fail':r.get('failure_reason')})
c=collections.Counter()
for x in rows:c[('TP' if x['dec'] else 'FN') if x['truth'] else ('FP' if x['dec'] else 'TN')]+=1
print('probes',len(rows),dict(c))
for x in rows:
    lab=('TP' if x['dec'] else 'FN') if x['truth'] else ('FP' if x['dec'] else 'TN')
    if lab in('FN','FP','TN'):
        print(lab,x['file'][:70],x['k'],'pad=%.1fmm'%(1000*x['pad']) if x['pad'] is not None else '', 'follow=%.2f'%x['follow'] if x['follow'] is not None else '',
              'kerf=',[round(1000*k,1) for k in (x['kerf'] or [])],'bf=%.2f'%(x['bf'] or 0))
json.dump(rows,open(sys.argv[2] if len(sys.argv)>2 else '/dev/null','w'),indent=1)
