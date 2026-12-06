"""Apply the DP selection rule (evidence/v3/dp/SELECTION_RULE.md) to the
validation-rollout summaries and write evidence/v3/dp/SELECTED.{json,md}.

  .venv/bin/python scripts/v3_dp_select.py --state DPstate_V0 DPstate_V1 --image DPimage_V0 DPimage_V2 --cands best last
Rule: most validation successes (20 scenes) -> lower validation denoising loss
-> earlier (variant number, then iteration). Every candidate must have all 20 trials.
"""
import argparse,json,hashlib,subprocess
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];EV=ROOT/'evidence/v3/dp'

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()

def pick(runs,cands):
    rows=[]
    for run in runs:
        v=json.loads((EV/'val_rollouts'/f'{run}.json').read_text())
        for c in v['candidates']:
            if c['name'] not in cands:continue
            assert c['n_trials']==20,f"{run} {c['tag']}: {c['n_trials']}/20 trials"
            rows.append({'run':run,'variant':run.split('_')[1],'candidate':c['name'],'iter':c['iter'],'file':c['file'],
                         'successes':c['successes'],'n':c['n_trials'],'val_denoise_loss':c['val_denoise_loss']})
    key=lambda r:(-r['successes'],r['val_denoise_loss'],int(r['variant'][1:]),r['iter'])
    rows.sort(key=key);return rows

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--state',nargs='+',required=True);ap.add_argument('--image',nargs='+',default=None)
    ap.add_argument('--cands',nargs='+',default=['best','last']);a=ap.parse_args()
    out={};md=['# DP 选定记录（数据选择记录，按 SELECTION_RULE.md 机械执行；scripts/v3_dp_select.py）','',
               f"生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}（本机 EST）；候选集合：{' + '.join(a.cands)}（时间原因，见 VARIANTS.md / STATUS DECISION）。",'']
    for method,runs in (('DPstate',a.state),('DPimage',a.image)):
        if not runs:md+=[f'## {method}: 验证 rollout 未完成，待选',''];continue
        rows=pick(runs,a.cands);s=rows[0]
        out[method]={**s,'sha256':sha(s['file']),'rule':'evidence/v3/dp/SELECTION_RULE.md','ranking':rows}
        md+=[f'## {method}: 选定 {s["run"]} {s["candidate"]} @ {s["iter"]}（验证成功 {s["successes"]}/20，验证去噪损失 {s["val_denoise_loss"]:.6f}）',
             f'- checkpoint：`{s["file"]}`','- sha256：`'+out[method]['sha256']+'`','','| 排名 | 变体 | 候选 | 迭代 | 验证成功 /20 | 验证去噪损失 |','|---:|---|---|---:|---:|---:|']
        md+=[f'| {i+1} | {r["variant"]} | {r["candidate"]} | {r["iter"]} | {r["successes"]} | {r["val_denoise_loss"]:.6f} |' for i,r in enumerate(rows)]+['']
    old=json.loads((EV/'SELECTED.json').read_text()) if (EV/'SELECTED.json').exists() else {}
    out={**old,**out}
    (EV/'SELECTED.json').write_text(json.dumps(out,indent=1)+'\n');(EV/'SELECTED.md').write_text('\n'.join(md)+'\n')
    print('\n'.join(md))
