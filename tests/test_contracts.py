"""Behavioral contracts: conservation, invalid configuration, API validation."""
from types import SimpleNamespace
import json
import numpy as np
import pytest
from dualcut.config import Config
from functools import partial
LConfig=partial(Config,tissue_model="box",knife_model="box")  # first-round (legacy) model
from dualcut.tissue import Tissue
from dualcut.agent import GPTPlanner,RulePlanner

def test_cut_balances_angular_momentum():
    t=Tissue(LConfig());p=t.rest.copy();k=p[t.seams[4]].mean(0)+[.01,0,.001]
    # Elastoplastic process zone: load past yield, check balance every step.
    for _ in range(60):
        f,knife=t.cutting_forces(p,np.zeros_like(p),k,np.array([.02,0,-.01]),np.eye(3),.001)
        torque=np.cross(p,f).sum(0)+np.cross(k,knife)+t.last_knife_torque
        assert np.allclose(f.sum(0)+knife,0,atol=1e-12)
        assert np.allclose(torque,0,atol=1e-12)
    assert np.linalg.norm(knife)>0 and t.energy.sum()>0

def test_damage_monotone_reset_and_area_scaling():
    t=Tissue(LConfig());p=t.rest;k=p[t.seams[4]].mean(0)
    previous=t.damage.copy()
    for _ in range(300):
        t.cutting_forces(p,np.zeros_like(p),k,[.02,0,-.01],np.eye(3),.001)
        assert np.all(t.damage>=previous);previous=t.damage.copy()
    assert np.all(t.energy<=t.critical_energy)
    coarse=t.critical_energy*len(t.seams)
    refined=Tissue(LConfig(nx=9,nz=5))
    assert refined.critical_energy*len(refined.seams)==pytest.approx(coarse)
    t.reset();assert np.all(t.damage==0) and np.all(t.energy==0)

@pytest.mark.parametrize('kwargs',[{'camera_hz':0},{'force_noise':-1},{'spring_k':float('nan')},{'nx':2.5}])
def test_bad_configuration_is_rejected(kwargs):
    with pytest.raises(ValueError):LConfig(**kwargs).validate()

def fake_agent(payload):
    g=GPTPlanner.__new__(GPTPlanner);g.goal='test';g.model='mock-no-network';g.trace=[]
    call=SimpleNamespace(type='function_call',name='execute_skill',arguments=json.dumps(payload))
    g.client=SimpleNamespace(responses=SimpleNamespace(create=lambda **kw:SimpleNamespace(output=[call],id='mock')))
    return g

def test_mock_api_validated_and_illegal_tool_rejected():
    assert fake_agent({'skill':'observe'}).choose({'allowed_skills':['observe']})=='observe'
    with pytest.raises(ValueError):fake_agent({'skill':'cut'}).choose({'allowed_skills':['observe']})
    with pytest.raises(ValueError):fake_agent({'skill':'observe','qpos':[1]}).choose({'allowed_skills':['observe']})

def test_rule_retries_are_bounded():
    p=RulePlanner(1);s={'state':'RETRACTED','recent_results':[{'skill':'verify'}]}
    assert p.choose(s)=='observe';assert p.choose(s)=='release'

def test_orientation_error_does_not_accept_a_half_turn():
    from dualcut.control import orientation_error
    assert np.linalg.norm(orientation_error(np.diag([-1.,-1.,1.]),np.eye(3)))==pytest.approx(np.pi)

def test_missing_api_is_not_a_rule_success(tmp_path,monkeypatch):
    from dualcut.run import episode
    monkeypatch.delenv('OPENAI_API_KEY',raising=False)
    result=episode(LConfig(),tmp_path/'blocked',planner='gpt')
    assert not result['success'] and result['api_status']=='BLOCKED'
    assert result['events']==[] and result['sim_seconds']==0
