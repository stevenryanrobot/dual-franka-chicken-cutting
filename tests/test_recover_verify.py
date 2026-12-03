"""Recover skill gating, seam-yaw handling, vision verifier helpers."""
import numpy as np
import pytest
from dualcut.config import Config
from functools import partial
LConfig=partial(Config,tissue_model="box",knife_model="box")  # first-round (legacy) model
from dualcut.tissue import Tissue
from dualcut.agent import RulePlanner
from dualcut.vision import robust_line_points,ObservationError

def test_tissue_yaw_rotates_seam_and_keeps_rest_state():
    t=Tissue(LConfig(tissue_yaw=.1));mids=(t.rest[t.seams[:,0]]+t.rest[t.seams[:,1]])/2
    _,_,vh=np.linalg.svd(mids-mids.mean(0));d=vh[0]*np.sign(vh[0][0])
    assert np.arctan2(d[1],d[0])==pytest.approx(.1,abs=1e-6)
    assert np.max(np.abs(t.elastic_forces(t.rest,np.zeros_like(t.rest))))<1e-10

def test_robust_line_rejects_stray_pixel():
    x=np.linspace(-.05,.05,40);pts=np.c_[x,.01*x,np.full_like(x,.15)]
    stray=np.r_[pts,[[-.14,.0,.15]]];kept=robust_line_points(stray)
    assert len(kept)==40 and kept[:,0].min()>-.06
    with pytest.raises(ObservationError):robust_line_points(np.random.default_rng(0).uniform(-.1,.1,(20,3)))

def test_rule_planner_recovers_only_when_offered():
    p=RulePlanner()
    assert p.choose({'state':'PAUSED','allowed_skills':['abort','recover'],'recent_results':[]})=='recover'
    assert p.choose({'state':'PAUSED','allowed_skills':['abort'],'recent_results':[]})=='abort'

@pytest.mark.integration
@pytest.mark.parametrize('fault,offered',[('OBSERVATION_UNCERTAIN',True),('TISSUE_SLIP',True),('LATERAL_DEVIATION',True),
                                          ('FORBIDDEN_CONTACT',False),('KNIFE_OVERLOAD',False),('HOLD_OVERLOAD',False),('NONFINITE_STATE',False)])
def test_recover_gating_after_faults(fault,offered):
    from dualcut.simulation import Simulation,SimulationError
    from dualcut.skills import SkillExecutor
    sim=Simulation(LConfig(max_recoveries=1));e=SkillExecutor(sim)
    def boom():raise SimulationError(f'{fault}: injected')
    e.do_observe=boom;e.ALLOWED=dict(e.ALLOWED,READY={'observe'})
    r=e.execute('observe')
    assert r.status=='FAILED' and e.state=='PAUSED'
    assert ('recover' in e.allowed())==offered and 'abort' in e.allowed()
    if not offered:
        # After collision/overload nothing but abort; recover is rejected.
        assert e.execute('recover').status=='REJECTED' and not e.holding
    else:
        e.recoveries=1;assert 'recover' not in e.allowed()  # budget exhausted
    assert e.execute('abort').status=='OK' and e.state=='ABORTED'
    sim.close()

@pytest.mark.integration
def test_misaligned_knife_reference_does_not_jump():
    """The cut reference is rate limited even if the re-observed seam centre moved."""
    from dualcut.simulation import Simulation
    from dualcut.skills import SkillExecutor
    sim=Simulation(LConfig(cut_timeout=.3));e=SkillExecutor(sim)
    for sk in ('observe','stabilize','align'):assert e.execute(sk).status=='OK'
    e.observation.center=[e.observation.center[0]+.02,e.observation.center[1]]
    assert e.execute('cut').status=='OK'
    assert sim.peak_force<3.
    sim.close()

@pytest.mark.slow
@pytest.mark.render
def test_marker_occlusion_is_recovered_and_vision_verified(tmp_path):
    from dualcut.run import episode
    s=episode(LConfig(dist_occlusion_start=13.,dist_occlusion_duration=2.5),tmp_path/'occl','rgbd')
    choices=[e['choice'] for e in s['events']]
    assert 'recover' in choices and s['success'] and s['vision_verified']
    assert s['recover_log'][0]['fault']=='OBSERVATION_UNCERTAIN' and s['recover_log'][0]['retract_path']=='confirmed'
    assert all(not v['mode']=='oracle_graph' for v in s['verify_log'])
