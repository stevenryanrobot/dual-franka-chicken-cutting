"""Ablation G (dualcut.v3.ablation). Development seeds only (cut_w4: 44000-44099).

Fast: constant feed semantics, scene definitions, formal trial order (round robin, paired seeds),
executor patch is restored.
Slow (integration): group B through run_group is bit-identical to a direct SM run_skill_episode
(timeseries hash), also after a group-A episode in the same process (patch does not leak); group A
really runs the constant feed (and differs from B).
"""
import hashlib,os
import numpy as np
import pytest
os.environ.setdefault('MUJOCO_GL','egl')
from dualcut.skills import SkillExecutor
from dualcut.v3 import ablation as ab
from dualcut.v3 import skill_episode as se
from dualcut.v3.scenarios import train_overrides,s2_overrides

def test_constant_feed_ignores_force_and_ramps_like_admittance():
    f=ab.ConstantFeed(.0035);dt=.01
    v=[f.update(F,dt) for F in (0.,50.,-3.,2.,2.,9.)]
    assert v[:3]==pytest.approx([.001,.002,.003]) and v[3:]==pytest.approx([.0035]*3)
    f.velocity=0.;f.filtered=0.     # do_recover resets these
    assert f.update(100.,dt)==pytest.approx(.001)
    with pytest.raises(ValueError):ab.ConstantFeed(0.)

def test_scenes():
    s=73123
    assert ab.g_overrides('G_nominal',s)==train_overrides(s)
    lo=ab.g_overrides('G_resist_low',s);hi=ab.g_overrides('G_resist_high',s)
    assert (lo['fl_k'],lo['fl_gc'],hi['fl_k'],hi['fl_gc'])==(20.,10.,30.,22.)
    assert {k:v for k,v in lo.items() if k not in ('fl_k','fl_gc')}=={k:v for k,v in train_overrides(s).items() if k!='fl_k'}
    off=ab.g_overrides('G_offset',s);assert off==s2_overrides('lateral_offset',s) and .025<=abs(off['center_y'])<=.035
    with pytest.raises(ValueError):ab.g_overrides('nope',s)

def test_trial_order_round_robin_and_paired():
    T=ab.g_trials();assert len(T)==3*4*10
    assert len({(t['group'],t['scene'],t['seed']) for t in T})==120
    # every cell gets its i-th seed before any cell gets its (i+1)-th
    assert [t['index'] for t in T]==sorted(t['index'] for t in T)
    for scene in ab.G_SCENES:
        seeds={g:[t['seed'] for t in T if t['group']==g and t['scene']==scene] for g in ab.G_GROUPS}
        assert seeds['A']==seeds['B']==seeds['C'] and len(seeds['A'])==10
    assert all(73000<=t['seed']<=73309 for t in T)

def test_executor_patch_restored():
    with ab.executor_class(ab.fixed_feed_executor(.003)):
        assert se.SkillExecutor is not SkillExecutor and issubclass(se.SkillExecutor,SkillExecutor)
    assert se.SkillExecutor is SkillExecutor
    try:
        with ab.executor_class(ab.fixed_feed_executor(.003)):raise RuntimeError
    except RuntimeError:pass
    assert se.SkillExecutor is SkillExecutor

def _h(p):
    p=p/'timeseries.csv';return hashlib.sha256(p.read_bytes()).hexdigest()

@pytest.mark.integration
@pytest.mark.slow
def test_group_B_bit_identical_to_SM_and_A_uses_fixed_feed(tmp_path):
    o=train_overrides(44010)
    ref=se.run_skill_episode(o,tmp_path/'sm',planner='rule',video=False)
    a=ab.run_group('A',o,tmp_path/'a',speed=.003,video=False)
    b=ab.run_group('B',o,tmp_path/'b',video=False)
    assert _h(tmp_path/'sm')==_h(tmp_path/'b')
    assert b['success']==ref['success'] and b['sim_seconds']==ref['sim_seconds'] and b['ablation_group']=='B'
    assert a['ablation_group']=='A' and a['feed_mode']=='fixed' and a['fixed_feed_speed_mps']==.003
    assert _h(tmp_path/'a')!=_h(tmp_path/'b')
    assert se.SkillExecutor is SkillExecutor
