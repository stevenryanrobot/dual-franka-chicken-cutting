"""v3 ablation G (control layer): does the force feedback in the cutting skill matter?

Groups (same scene, same RGB-D perception, same skill library / IK / servo / watchdog):
  A  RulePlanner + FIXED feed: the right-arm feed admittance is replaced by a constant
     feed speed (calibrated: mean in-meat feed of the admittance on nominal development
     scenes, evidence/v3/calibration/fixed_feed/). Everything else is the SM code path.
  B  RulePlanner + force-feedback admittance (= SM, unmodified).
  C  GPTPlannerV3 (gpt-6.2-sol) + the same admittance (= AG, unmodified).

Group A is implemented here, without touching dualcut.skills / dualcut.v3.skill_episode:
FixedFeedExecutor is a SkillExecutor whose `feed` object returns a constant speed
(controller stays 'force', so every other line of do_cut is the same code path), and
run_group() installs it as dualcut.v3.skill_episode.SkillExecutor for the duration of one
episode. Groups B/C call run_skill_episode unchanged (B bit-identical to SM, see
tests/test_v3_ablation.py). The evaluator-side posthoc probe uses its own
dualcut.skills.SkillExecutor and is identical for every group.

Scenes g_overrides(kind, seed) (formal seeds 73000+, PREREGISTRATION is authoritative):
  G_nominal      train_overrides(seed)
  G_resist_low   train_overrides(seed) with fl_k=20, fl_gc=10   (low end: fl_k training range
                 lower bound; Gc = v2 acceptance low material case)
  G_resist_high  train_overrides(seed) with fl_k=30, fl_gc=22   (high end: fl_k training range
                 upper bound; Gc = v2 acceptance high material case)
  G_offset       s2_overrides('lateral_offset', seed): centre y offset +-25..35 mm
                 (identical definition to the S2 lateral_offset class)
"""
import contextlib,json
from pathlib import Path
import numpy as np
from ..skills import SkillExecutor
from .scenarios import train_overrides,s2_overrides

# ---------------------------------------------------------------- group A: fixed feed
CALIB_FILE=Path(__file__).resolve().parents[3]/'evidence/v3/calibration/fixed_feed/fixed_feed.json'
REF_ACCEL=.1     # m/s^2: the same reference-acceleration limit the admittance applies (dualcut.control.Admittance)

class ConstantFeed:
    """Drop-in for dualcut.control.Admittance in the cutting loop: ignores the wrist
    force and returns a constant feed speed. The speed is approached from the current
    reference velocity with the admittance's own 0.1 m/s^2 reference-acceleration limit
    (no step in the reference at the start of a stroke); no retraction on high force.
    `filtered`/`velocity` exist because do_recover resets them."""
    def __init__(self,speed,accel=REF_ACCEL):
        if not (np.isfinite(speed) and speed>0):raise ValueError('fixed feed speed must be > 0')
        self.speed=float(speed);self.accel=float(accel);self.filtered=0.;self.velocity=0.;self.calls=0
    def update(self,force,dt):
        self.calls+=1
        self.velocity+=float(np.clip(self.speed-self.velocity,-self.accel*dt,self.accel*dt))
        return self.velocity

def calibrated_speed():
    d=json.loads(CALIB_FILE.read_text());return float(d['fixed_feed_speed_mps'])

def fixed_feed_executor(speed):
    class FixedFeedExecutor(SkillExecutor):
        FIXED_FEED_SPEED=float(speed)
        def __init__(self,*a,**k):
            super().__init__(*a,**k)
            self.feed=ConstantFeed(self.FIXED_FEED_SPEED)
    return FixedFeedExecutor

@contextlib.contextmanager
def executor_class(cls):
    """Temporarily make run_skill_episode build `cls` instead of SkillExecutor."""
    from . import skill_episode as se
    old=se.SkillExecutor;se.SkillExecutor=cls
    try:yield
    finally:se.SkillExecutor=old

class RecordingFeed:
    """Calibration only: wraps the real admittance and logs every update (wrist force, speed)."""
    def __init__(self,inner,sim):self.inner=inner;self.sim=sim;self.log=[]
    def __getattr__(self,k):return getattr(self.inner,k)
    def __setattr__(self,k,v):
        if k in ('inner','sim','log'):object.__setattr__(self,k,v)
        else:setattr(self.inner,k,v)
    def update(self,force,dt):
        v=self.inner.update(force,dt);self.log.append((float(self.sim.data.time),float(force),float(v),float(dt)));return v

# ---------------------------------------------------------------- scenes
G_SCENES=('G_nominal','G_resist_low','G_resist_high','G_offset')
RESIST={'G_resist_low':{'fl_k':20.,'fl_gc':10.},'G_resist_high':{'fl_k':30.,'fl_gc':22.}}
G_GROUPS=('A','B','C')
G_SEED0=73000
G_N=10

def g_overrides(kind,seed):
    if kind=='G_nominal':return train_overrides(seed)
    if kind in RESIST:return {**train_overrides(seed),**RESIST[kind]}
    if kind=='G_offset':return s2_overrides('lateral_offset',seed)
    raise ValueError(kind)

def g_seeds(k,round_k=1):
    """PREREGISTRATION §1b: scene k of test round round_k uses 73000+100k+10(round_k-1)+i, i=0..9."""
    return [G_SEED0+100*k+10*(round_k-1)+i for i in range(G_N)]

def g_trials(round_k=1):
    """Formal trial list in round-robin order: seed index i over all (group, scene)
    cells before seed index i+1 (balanced N if stopped early). Same seeds in every
    group (paired); scene k uses seeds 73000+100k+10(round_k-1) .. +9 (round 1: 73000+100k .. +9)."""
    out=[]
    for i in range(G_N):
        for k,scene in enumerate(G_SCENES):
            s=g_seeds(k,round_k)[i]
            for g in G_GROUPS:out.append({'group':g,'scene':scene,'seed':s,'index':i})
    return out

GROUP_DEF={'A':{'planner':'rule','feed':'fixed'},'B':{'planner':'rule','feed':'admittance'},'C':{'planner':'gpt','feed':'admittance'}}

def run_group(group,overrides,out,speed=None,**kw):
    """One episode of ablation group A/B/C via dualcut.v3.skill_episode.run_skill_episode."""
    from .skill_episode import run_skill_episode
    gd=GROUP_DEF[group];extra=dict(kw.pop('extra',None) or {})
    extra.update(ablation='G',ablation_group=group,feed_mode=gd['feed'])
    if gd['feed']=='fixed':
        speed=calibrated_speed() if speed is None else float(speed)
        extra.update(method='G_A_fixedfeed',controller='fixed_feed',fixed_feed_speed_mps=speed,fixed_feed_calibration=str(CALIB_FILE.relative_to(CALIB_FILE.parents[4])))
        with executor_class(fixed_feed_executor(speed)):
            return run_skill_episode(overrides,out,planner='rule',extra=extra,**kw)
    return run_skill_episode(overrides,out,planner=gd['planner'],extra=extra,**kw)
