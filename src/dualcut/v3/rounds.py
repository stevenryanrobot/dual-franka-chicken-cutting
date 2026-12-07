"""Formal test rounds (v3 PREREGISTRATION §1b; v4 PREREGISTRATION_r2): where each round's preregistration, outputs and
videos live, and the pre-run checks the formal runners apply. Round 1 keeps the v3 behaviour exactly."""
import json,subprocess
from pathlib import Path
CC=Path.home()/'Documents/chicken_cutting'
ROUNDS={
    1:{'prereg':'evidence/v3/PREREGISTRATION.md','tag':None,'formal':'evidence/v3/formal','videos':CC/'data_v3/formal_videos',
       'scene_check':None},
    2:{'prereg':'evidence/v4/PREREGISTRATION_r2.md','tag':'v4-prereg-r2','formal':'evidence/v4/formal','videos':CC/'data_v4/formal_videos',
       'scene_check':'evidence/v4/scene_build_check_r2/scene_build_check.json'},
}

def info(k):
    if k not in ROUNDS:raise SystemExit(f'REFUSED: test round {k} has no preregistration entry in dualcut.v3.rounds')
    return ROUNDS[k]

def _git(repo,*a):
    p=subprocess.run(['git',*a],cwd=repo,capture_output=True,text=True);return p.returncode,p.stdout.strip()

def check_registered(repo,k):
    """Round k may run only if its preregistration file is committed in `repo` (the checkout the runner lives in) and,
    for k >= 2, the round's tag exists and is an ancestor of (or equal to) HEAD. Returns None or a refusal message."""
    r=info(k);repo=Path(repo)
    if not _git(repo,'log','--oneline','--',r['prereg'])[1]:
        return f"REFUSED: {r['prereg']} is not committed in {repo} (round {k} formal seeds may not be run)"
    if r['tag']:
        if _git(repo,'rev-parse','-q','--verify',f"refs/tags/{r['tag']}")[0]!=0:
            return f"REFUSED: tag {r['tag']} does not exist (round {k} is not preregistered yet)"
        if _git(repo,'merge-base','--is-ancestor',r['tag'],'HEAD')[0]!=0:
            return f"REFUSED: HEAD of {repo} does not contain tag {r['tag']}"
    return None

def excluded(repo,k):
    """{(suite, kind, seed)} of round-k scenes that cannot be built (PREREGISTRATION_r2 §3: scene-build check before the
    tag, D3 precedent: excluded for every method, no replacement seeds). Round 1: empty (v3 behaviour unchanged;
    S1 70007 is handled by DEVIATIONS D3). For k >= 2 the committed check file is required."""
    r=info(k)
    if not r['scene_check']:return set()
    f=Path(repo)/r['scene_check']
    if not f.exists():raise SystemExit(f'REFUSED: round {k} scene-build check {f} is missing')
    d=json.loads(f.read_text())
    if d.get('round')!=k:raise SystemExit(f'REFUSED: {f} is for round {d.get("round")}, not {k}')
    return {(x['suite'],x['kind'],int(x['seed'])) for x in d['rows'] if not x['buildable']}
