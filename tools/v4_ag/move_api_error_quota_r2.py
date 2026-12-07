"""Round 2: move AG / G-C trials that failed with API_ERROR because the OpenAI credit ran out (HTTP 429 in their
gpt_trace.json api_error records, confirmed by a probe returning insufficient_quota / credit_balance_exhausted - the
caller only runs this after such a probe) out of the formal tree, keeping them, so the idempotent runners rerun the same
seeds when the credit is back (PREREGISTRATION_r2; v3 DEVIATIONS D1 precedent).
  <EVID>/formal/<S>/AG/<kind>/seed_N   -> <EVID>/formal_api_error_quota/<S>/AG/<kind>/seed_N[__2, __3 ...]
  <EVID>/formal/G/C/<scene>/seed_N     -> <EVID>/formal_api_error_quota/G/C/<scene>/seed_N[...]
  <DATA>/formal_videos/<same rel>      -> <DATA>/formal_api_error_quota_videos/<same rel>[...]
API_ERROR trials listed in <DATA>/ag_r2_genuine_api_errors.txt (probe was OK right after them: not quota) are not moved.
Usage: move_api_error_quota_r2.py [--do]   (default: dry listing)
"""
import json,os,shutil,sys
from pathlib import Path
CC=Path.home()/'Documents/chicken_cutting'
EVID=Path(os.environ.get('AG_EVID',CC/'dual_franka_cutting/evidence/v4'));DATA=Path(os.environ.get('AG_DATA',CC/'data_v4'))
F=EVID/'formal';Q=EVID/'formal_api_error_quota';VF=DATA/'formal_videos';VQ=DATA/'formal_api_error_quota_videos'

def free(p):
    if not p.exists():return p
    k=2
    while p.with_name(f'{p.name}__{k}').exists():k+=1
    return p.with_name(f'{p.name}__{k}')

def main(do):
    gen=set()
    g=DATA/'ag_r2_genuine_api_errors.txt'
    if g.exists():gen={l.split()[0] for l in g.read_text().splitlines() if l.strip()}
    res=list(F.glob('S[123]/AG/*/seed_*/result.json'))+list(F.glob('G/C/*/seed_*/result.json'));n=0
    for f in sorted(res):
        d=f.parent;rel=d.relative_to(F)
        try:r=json.loads(f.read_text())
        except Exception:continue
        if r.get('failure_reason')!='API_ERROR' or str(rel) in gen:continue
        try:calls=json.loads((d/'gpt_trace.json').read_text())['calls']
        except Exception:calls=[]
        if not any(c.get('kind')=='api_error' and c.get('status_code')==429 for c in calls):continue
        dst=free(Q/rel);print('mv',d,'->',dst);n+=1
        if do:
            dst.parent.mkdir(parents=True,exist_ok=True);shutil.move(str(d),str(dst))
            v=VF/rel
            if v.exists():vd=free(VQ/rel);vd.parent.mkdir(parents=True,exist_ok=True);shutil.move(str(v),str(vd))
    print(n,'trial(s)',('moved' if do else 'would be moved'))

if __name__=='__main__':main('--do' in sys.argv)
