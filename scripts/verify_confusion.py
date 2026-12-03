#!/usr/bin/env python3
"""Vision separation verifier vs. evaluator fracture-graph truth (confusion matrix).

Each episode runs the rule planner in RGB-D mode with max_recoveries=0, so it
yields exactly one post-retract vision_probe judgement. Negative scenarios are
genuinely incomplete cuts produced by the physics (short cut timeout, tougher
material); nothing is faked. Evaluation seeds 500-5xx are separate from the
dev seed 0 used to choose the threshold and the formal 200-229/300-329 sets.
Failed/inconclusive trials are kept and reported.
"""
import argparse,json,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

def scenarios_legacy():
    out=[]
    # Expected positives: position + orientation jitter, some with force noise.
    for i,seed in enumerate(range(500,512)):
        out.append((f'full_cut_seed{seed}',{'seed':seed,'position_jitter':.004,'yaw_jitter':.08,'force_noise':.05 if i%3==2 else 0.}))
    # Row-wise incomplete cuts: stroke ends early.
    for t in (0.5,4.0,5.0,7.0):
        for seed in (520,521):
            out.append((f'short_cut_{t}s_seed{seed}',{'seed':seed,'position_jitter':.004,'cut_timeout':t}))
    # Tougher material than the force target can cut in the stroke.
    for gc,seed in ((60.,531),(80.,532)):
        out.append((f'tough_gc{gc:.0f}_seed{seed}',{'seed':seed,'position_jitter':.004,'fracture_gc':gc}))
    # Hard negatives: only end columns stay intact. A blade too short to
    # cover the seam ends, and the yaw-alignment ablation (align_yaw=0,
    # original world-x sawing) on rotated specimens.
    for seed in (540,541):
        out.append((f'short_blade_seed{seed}',{'seed':seed,'position_jitter':.004,'knife_half_length':.05}))
    for yaw in (.09,.10,.11,-.10,-.12):
        out.append((f'noalign_yaw{yaw:+.2f}',{'seed':550,'tissue_yaw':yaw,'align_yaw':0}))
    return out

def scenarios_fillet():
    out=[]
    # Expected positives: position + orientation jitter, some with force noise.
    for i,seed in enumerate(range(500,512)):
        out.append((f'full_cut_seed{seed}',{'seed':seed,'position_jitter':.004,'yaw_jitter':.08,'force_noise':.05 if i%3==2 else 0.}))
    # Incomplete cuts: stroke ends early (cut phase lasts ~7-9 s nominally).
    for t in (1.0,3.0,5.0,6.5):
        for seed in (520,521):
            out.append((f'short_cut_{t}s_seed{seed}',{'seed':seed,'position_jitter':.004,'cut_timeout':t}))
    # Tougher material than the force-limited stroke can cut.
    for gc,seed in ((60.,531),(90.,532)):
        out.append((f'tough_gc{gc:.0f}_seed{seed}',{'seed':seed,'position_jitter':.004,'fl_gc':gc}))
    # Hard negatives: knife stops above the board, leaving a thin uncut
    # bottom layer (a hinge of 4-8 mm) across the whole width.
    for clr,seed in ((.007,540),(.009,541),(.011,542),(.013,543)):
        out.append((f'bottom_hinge_{clr*1000:.0f}mm_seed{seed}',{'seed':seed,'position_jitter':.004,'cut_bottom_clearance':clr}))
    return out

LEGACY=False
def scenarios():
    return scenarios_legacy() if LEGACY else scenarios_fillet()

def run(item,root):
    import os;os.environ.setdefault('MUJOCO_GL','egl')
    from dualcut.config import Config
    from dualcut.run import episode
    name,over=item
    base={'tissue_model':'box','knife_model':'box'} if over.pop('_legacy',False) else {}
    s=episode(Config.load(max_recoveries=0,**base,**over),Path(root)/name,'rgbd','force')
    v=s['verify_log'][0] if s['verify_log'] else None
    return {'case':name,'overrides':over,'episode_success':s['success'],'failure':s['failure'],
            'vision_decision':None if v is None else v['decision'],
            'follow_ratio':None if v is None else v['follow_ratio'],
            'truth_separated':None if v is None else v['graph_truth_separated'],
            'truth_broken_fraction':s['broken_fraction'] if v is None else v['graph_truth_broken_fraction']}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',default='runs/verify_confusion');p.add_argument('--jobs',type=int,default=6);p.add_argument('--legacy',action='store_true');a=p.parse_args()
    LEGACY=a.legacy
    items=[(n,{**o,'_legacy':True} if a.legacy else o) for n,o in scenarios()]
    root=Path(a.out);root.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(a.jobs) as ex:rows=list(ex.map(run,items,[root]*len(items)))
    for r in rows:r['overrides'].pop('_legacy',None)
    judged=[r for r in rows if r['vision_decision'] is not None]
    cm={'TP':sum(r['vision_decision'] and r['truth_separated'] for r in judged),
        'FP':sum(r['vision_decision'] and not r['truth_separated'] for r in judged),
        'FN':sum((not r['vision_decision']) and r['truth_separated'] for r in judged),
        'TN':sum((not r['vision_decision']) and not r['truth_separated'] for r in judged),
        'no_judgement':len(rows)-len(judged)}
    result={'confusion_matrix':cm,'trials':rows,'threshold':'see config verify_follow_ratio','positive_class':'separated'}
    (root/'CONFUSION.json').write_text(json.dumps(result,indent=2)+'\n')
    lines=['# Vision separation verifier vs fracture-graph truth','',
           '| | truth: separated | truth: NOT separated |','|---|---:|---:|',
           f"| vision: separated | TP {cm['TP']} | FP {cm['FP']} |",f"| vision: NOT separated | FN {cm['FN']} | TN {cm['TN']} |",'',
           f"No judgement (episode failed before verify): {cm['no_judgement']}",'',
           '| case | truth broken fraction | follow ratio | vision | truth | episode success | failure |','|---|---:|---:|---|---|---|---|']
    for r in rows:
        fr='' if r['follow_ratio'] is None else f"{r['follow_ratio']:.3f}"
        lines.append(f"| {r['case']} | {r['truth_broken_fraction']:.2f} | {fr} | {r['vision_decision']} | {r['truth_separated']} | {r['episode_success']} | {r['failure'] or ''} |")
    (root/'CONFUSION.md').write_text('\n'.join(lines)+'\n');print('\n'.join(lines))
    sys.exit(0 if cm['FP']==0 and cm['FN']==0 and cm['no_judgement']==0 else 2)
