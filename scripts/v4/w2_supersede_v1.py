"""v4_w2: script v1 released right after a NOT-separated verify (no re-cut pass). Episodes are deterministic up to the
first NOT-separated verify, so a v1 episode WITHOUT one is identical under v2; a v1 episode WITH one is moved (not
deleted) to superseded_script_v1/ (data and evidence) and rerun with v2 by the batch (same list)."""
import json,shutil
from pathlib import Path
D=Path.home()/'Documents/chicken_cutting/data_v4/dev/v4_w2';E=Path(__file__).resolve().parents[2]/'evidence/v4/dev/v4_w2/episodes'
README=('Superseded: dev script v1 (scripts/v4/w2_dev_episode.py before the re-cut change) released immediately after a\n'
        'NOT-separated verify. v2 does up to two extra passes on the same line (as the round-1 AG and the prompt allow).\n'
        'Episodes without a NOT-separated verify are identical under v1 and v2 (deterministic) and were kept.\n')
README2=('Superseded: clear_view v1 (only the observe in state VERIFIED cleared the view). v2 (skills.CLEAR_VIEW_VERSION=2)\n'
         'also clears the view before a NEW parameterised line computed from an occluded view (after a NOT-separated verify\n'
         'or a recover). Episodes without either event behave identically under v1 and v2 and were kept.\n')
for f in sorted(D.glob('S3_*_script_seed*/result.json')):
    r=json.load(open(f));w=r.get('v4_w2') or {}
    neg=any(v.get('decision') is False for v in r.get('verify_log',[]))
    if w.get('script_version',1)<2 and neg:sub,why='superseded_script_v1',README
    elif w.get('clear_view',False) and w.get('clear_view_version',1)<2 and (neg or r.get('recoveries',0)>0):sub,why='superseded_clear_view_v1',README2
    else:continue
    for root in (D,E):
        src=root/f.parent.name;dst=root/sub/f.parent.name
        if src.exists():
            dst.parent.mkdir(parents=True,exist_ok=True);(dst.parent/'README.md').write_text(why)
            if dst.exists():shutil.rmtree(dst)
            shutil.move(str(src),str(dst))
    print(sub,f.parent.name)
