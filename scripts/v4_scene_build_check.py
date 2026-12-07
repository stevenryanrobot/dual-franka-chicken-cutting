"""Round-k scene-build check (PREREGISTRATION_r2 §3: allowed before the tag; runs NO method).

For every formal (suite, kind, seed) of test round k, only constructs Simulation(Config.load(**overrides)) -- the
same call every runner makes before a method acts -- and records whether it raises (DEVIATIONS D3 precedent:
v3 S1 seed 70007 raised 'fillet stiffness too high for mass scaling at 1 ms'). No step(), no planner, no policy,
no evaluator. Output: JSON list + markdown table.

  PYTHONPATH=src MUJOCO_GL=egl .venv/bin/python scripts/v4_scene_build_check.py --round 2 --out evidence/v4/scene_build_check_r2
"""
import argparse,json,os,sys,time,traceback
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
REPO=Path(__file__).resolve().parents[1];sys.path.insert(0,str(REPO/'src'))

def scenes(k):
    from dualcut.v3.scenarios import formal_trials,S2_KINDS
    from dualcut.v3.ablation import G_SCENES,g_overrides
    out=[]
    for s in ('S1','S2','S3'):
        for t in formal_trials(s,'AG',k):      # AG = the largest list (S3: all 10 seeds); SM/DP use a prefix of it
            out.append((s,t['kind'],t['seed'],t['overrides']))
    for g,scene in enumerate(G_SCENES):
        for i in range(10):
            seed=73000+100*g+10*(k-1)+i;out.append(('G',scene,seed,g_overrides(scene,seed)))
    return out

def main():
    a=argparse.ArgumentParser();a.add_argument('--round',type=int,required=True);a.add_argument('--out',required=True);a=a.parse_args()
    from dualcut.config import Config
    from dualcut.simulation import Simulation
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True);rows=[]
    for suite,kind,seed,ov in scenes(a.round):
        t=time.perf_counter()
        try:
            sim=Simulation(Config.load(**ov));ok,err=True,None;del sim
        except Exception as e:ok,err=False,f'{type(e).__name__}: {e}'
        rows.append({'suite':suite,'kind':kind,'seed':seed,'buildable':ok,'error':err,'seconds':round(time.perf_counter()-t,2)})
        print(json.dumps(rows[-1]),flush=True)
    import subprocess
    commit=subprocess.run(['git','rev-parse','HEAD'],cwd=REPO,capture_output=True,text=True).stdout.strip()
    (out/'scene_build_check.json').write_text(json.dumps({'round':a.round,'git_commit':commit,'date':time.strftime('%F %T %Z'),
        'note':'Simulation(Config.load(**overrides)) only; no method was run','rows':rows},indent=1)+'\n')
    bad=[r for r in rows if not r['buildable']]
    L=[f'# Round {a.round} scene-build check ({time.strftime("%F %H:%M %Z")}, code {commit[:7]})','',
       f'Only `Simulation(Config.load(**overrides))` per formal scene (no method, no stepping). Scenes: {len(rows)}; not buildable: **{len(bad)}**.','']
    from collections import Counter
    c=Counter((r['suite'],r['kind']) for r in rows)
    L+=['| suite | kind | seeds | n | not buildable |','|---|---|---|---|---|']
    for (s,k),n in c.items():
        ss=[r['seed'] for r in rows if (r['suite'],r['kind'])==(s,k)]
        L.append(f"| {s} | {k} | {min(ss)}–{max(ss)} | {n} | {', '.join(str(r['seed']) for r in bad if (r['suite'],r['kind'])==(s,k)) or '–'} |")
    if bad:L+=['','## Errors','']+[f"- {r['suite']}/{r['kind']}/{r['seed']}: `{r['error']}`" for r in bad]
    (out/'README.md').write_text('\n'.join(L)+'\n');print('\n'.join(L))

if __name__=='__main__':main()
