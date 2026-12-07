"""v3 scene randomisation and test-scenario definitions (single source of truth).

All randomisation is a deterministic function of the integer seed. Every
scene sets knife_contact_always=1 (same knife-tissue physics for every method).

Seed ranges (disjoint; see evidence/v3/PREREGISTRATION.md once committed):
  demos (SM recordings for DP training) 20000-29999
  DP validation (checkpoint selection)  30000-30999
  development / tuning                  40000-49999 (and the v2 tuning seeds 1000-1999)
  formal tests                          70000-79999 (S1 70000+, S2 71000+, S3 72000+)
"""
import numpy as np

TRAIN_MESHES=('fillet_v1','fillet_s1','fillet_s2')
TRAIN_RANGES={'fl_scale_x':(.95,1.15),'fl_scale_y':(.95,1.15),'fl_scale_z':(.95,1.15),
              'tissue_friction':(.6,1.0),'fl_k':(20.,30.)}
TRAIN_FIXED={'position_jitter':.010,'yaw_jitter':.15,'knife_contact_always':1}

def _rng(seed,stream):return np.random.default_rng([int(seed),int(stream)])

def train_overrides(seed):
    """In-distribution scene (training demos, DP validation, S1)."""
    r=_rng(seed,1);o={'seed':int(seed),**TRAIN_FIXED,'fl_mesh':TRAIN_MESHES[int(r.integers(len(TRAIN_MESHES)))]}
    for k,(lo,hi) in TRAIN_RANGES.items():o[k]=float(r.uniform(lo,hi))
    return o

# Preview-era kinds (definitions unchanged; 'slip_push' == 'slip_push_weak').
S2_KINDS_LEGACY=('slip_push','lens_occlusion','lateral_offset','shape_ood','stiffness_ood','slip_plus_occlusion')
# Full-phase S2 set (8 classes x 5 per method, V3_DESIGN §8.5; PREREGISTRATION is authoritative).
S2_KINDS=('slip_push_weak','slip_push_strong','lens_occlusion','lateral_offset','shape_ood','stiffness_ood',
          'push_occlusion_sync','bump_after_cut')
# Strong push: calibrated on development seeds 40200-40219 (scripts/v3_calib_strong_push.py,
# evidence/v3/calibration/strong_push/): slip (node-mean, +y) target 15-25 mm, > the 12 mm TISSUE_SLIP gate.
# Displacement-bounded hand push (cfg.dist_push_distance): commanded 30 mm in 0.3 s, force cap 8 N. Grid on
# 40200-40209: actual node-mean peak slip 15.4-27.1 mm (median 19.7), all on the board and observable; constant-force
# pulses were bimodal (meat flung off the board) - see evidence/v3/calibration/strong_push/SUPERSEDED_README.md.
STRONG_PUSH={'dist_push_force':8.,'dist_push_duration':.3,'dist_push_distance':.030}
WEAK_PUSH={'dist_push_force':2.5,'dist_push_duration':.2}

def s2_overrides(kind,seed):
    """Disturbed / out-of-distribution scene: an in-distribution base scene
    (same seed) plus one declared perturbation (or a declared combination).
    Every disturbance is triggered by simulation time (method independent)."""
    if kind not in S2_KINDS+S2_KINDS_LEGACY:raise ValueError(kind)
    o=train_overrides(seed);r=_rng(seed,2)
    if kind in ('slip_push','slip_push_weak','slip_plus_occlusion'):
        o.update(dist_push_start=float(r.uniform(13.,17.)),**WEAK_PUSH)
    if kind=='slip_push_strong':
        if STRONG_PUSH['dist_push_force'] is None:raise RuntimeError('strong push not calibrated yet')
        o.update(dist_push_start=float(r.uniform(13.,17.)),**STRONG_PUSH)
    if kind in ('lens_occlusion','slip_plus_occlusion'):
        t0=o.get('dist_push_start',float(r.uniform(13.,16.)))
        o.update(dist_occlusion_start=t0+(.1 if kind=='slip_plus_occlusion' else 0.),dist_occlusion_duration=float(r.uniform(2.5,6.)))
    if kind=='lateral_offset':
        o['center_y']=float(r.choice([-1.,1.])*r.uniform(.025,.035))
    if kind=='shape_ood':
        s=float(r.uniform(1.2,1.3));o.update(fl_mesh='fillet_s3',fl_scale_x=s,fl_scale_y=s,fl_scale_z=s)
    if kind=='stiffness_ood':
        o['fl_k']=float(r.uniform(10.,12.5))
    if kind=='push_occlusion_sync':
        # C1: someone reaches across the board - the arm blocks the camera and knocks the
        # meat at the same instant, during the first cut; the camera stays blocked 8-10 s.
        if STRONG_PUSH['dist_push_force'] is None:raise RuntimeError('strong push not calibrated yet')
        t0=float(r.uniform(13.,17.))
        o.update(dist_push_start=t0,**STRONG_PUSH,dist_occlusion_start=t0,dist_occlusion_duration=float(r.uniform(8.,10.)))
    if kind=='bump_after_cut':
        # C2: the board is knocked late in the task - in the nominal timeline mostly after the
        # first cut stroke (retract / verification), for long cuts still during the cut.
        if STRONG_PUSH['dist_push_force'] is None:raise RuntimeError('strong push not calibrated yet')
        o.update(dist_push_start=float(r.uniform(26.,32.)),**STRONG_PUSH)
    return o

# ---------------------------------------------------------------- S3 new instructions (natural language only)
# Goal text given verbatim to the planner. Targets / piece rules live in
# dualcut.v3.evaluator.TASKS (same ids). Episode limits are raised equally for
# every method (two cuts + re-cuts need more steps and time).
S3_INSTRUCTIONS={
 'I1_three_pieces':'把鸡胸切成三段（两刀）',
 'I2_cut_at_third':'在离左端 1/3 处切一刀',
 # v4 A3 (round 2; v3: '先把薄的那头修掉（切掉尖端约 1/5），再从中间切开'): explicit length fractions,
 # consistent with evaluator.TASKS (0.75, then 0.375 of the length from the left end).
 'I3_trim_tip_then_halve':'先把薄的那头修掉（从薄的一端切掉全长的 1/4），再把剩下的部分从长度正中间切成两段',
}
S3_LIMITS={'max_agent_steps':48,'max_episode_time':240.}

def s3_overrides(instruction_id,seed):
    """In-distribution scene (same randomisation as S1) with the S3 episode limits."""
    if instruction_id not in S3_INSTRUCTIONS:raise ValueError(instruction_id)
    return {**train_overrides(seed),**S3_LIMITS}

# ---------------------------------------------------------------- formal trial list (PREREGISTRATION §3)
S3_ORDER=('I1_three_pieces','I2_cut_at_third','I3_trim_tip_then_halve')   # instruction j = index+1
S3_SEEDS_PER={'AG':10,'SM':3,'DPstate':3,'DPimage':3}

def formal_seeds(suite,idx,round_k=1):
    """PREREGISTRATION §1b: seeds of test round k (k = 1, 2, ...). idx = S2 class c (0..7) or S3 instruction j (1..3)."""
    if suite=='S1':return [70000+100*(round_k-1)+i for i in range(30)]
    if suite=='S2':return [71000+100*idx+10*(round_k-1)+i for i in range(5)]
    if suite=='S3':return [72000+100*idx+10*(round_k-1)+i for i in range(10)]
    raise ValueError(suite)

def formal_trials(suite,method,round_k=1):
    """Formal (suite, kind, seed) list of test round k; identical scenes for every method. Ordered by seed index
    first, then class/instruction (rotation: every cell gets its first seeds before any cell gets later ones)."""
    from .agentic import GOAL_HALVES
    if suite=='S1':
        return [{'suite':'S1','kind':'normal','seed':s,'round':round_k,'instruction_id':'halves','goal':GOAL_HALVES,'overrides':train_overrides(s)}
                for s in formal_seeds('S1',0,round_k)]
    if suite=='S2':
        T=[{'suite':'S2','kind':k,'seed':s,'round':round_k,'instruction_id':'halves','goal':GOAL_HALVES,'overrides':s2_overrides(k,s),'_i':i}
           for c,k in enumerate(S2_KINDS) for i,s in enumerate(formal_seeds('S2',c,round_k))]
    elif suite=='S3':
        n=S3_SEEDS_PER[method]
        T=[{'suite':'S3','kind':k,'seed':s,'round':round_k,'instruction_id':k,'goal':S3_INSTRUCTIONS[k],'overrides':s3_overrides(k,s),'_i':i}
           for j,k in enumerate(S3_ORDER,1) for i,s in enumerate(formal_seeds('S3',j,round_k)[:n])]
    else:raise ValueError(suite)
    T.sort(key=lambda t:t.pop('_i'))          # stable: within a seed index, class/instruction order
    return T
