import numpy as np
import pytest
from dualcut.config import Config
from functools import partial
LConfig=partial(Config,tissue_model="box",knife_model="box")  # first-round (legacy) model
from dualcut.tissue import Tissue
from dualcut.control import Admittance
from dualcut.agent import validate_choice
from dualcut.vision import unproject,estimate_marker,ObservationError

def test_springs_zero_at_rest_and_force_balance():
    t=Tissue(LConfig());v=np.zeros_like(t.rest)
    assert np.max(np.abs(t.elastic_forces(t.rest,v)))<1e-10
    p=t.rest.copy();p[0]+=[.001,-.001,.002]
    assert np.linalg.norm(t.elastic_forces(p,v).sum(axis=0))<1e-10

def test_damping_dissipates():
    t=Tissue(LConfig());v=np.random.default_rng(1).normal(0,.001,t.rest.shape)
    assert np.sum(t.elastic_forces(t.rest,v)*v)<0

def test_no_damage_without_motion_or_contact():
    t=Tissue(LConfig());p=t.rest.copy();v=np.zeros_like(p);knife=p[t.seams[0]].mean(axis=0)
    nf,kf=t.cutting_forces(p,v,knife,np.zeros(3),np.eye(3),.001)
    assert np.all(t.damage==0) and np.all(kf==0)
    t.cutting_forces(p,v,knife+[0,0,.1],np.array([0,0,-.01]),np.eye(3),.001)
    assert np.all(t.damage==0)

def test_cutting_conserves_force_and_energy():
    t=Tissue(LConfig());p=t.rest;v=np.zeros_like(p);knife=p[t.seams[0]].mean(axis=0)
    velocity=np.array([.01,0,-.005]);dt=.001;work=0.;previous=t.damage.copy()
    for _ in range(200):
        nf,kf=t.cutting_forces(p,v,knife,velocity,np.eye(3),dt)
        assert np.linalg.norm(nf.sum(axis=0)+kf)<1e-10
        assert np.dot(kf,velocity)<=0
        work+=-np.dot(kf,velocity)*dt
        assert np.all(t.damage>=previous);previous=t.damage.copy()
    assert t.energy.sum()>0
    # Knife work = fracture (plastic) energy + recoverable process-zone energy
    # + non-negative O(dt) backward-Euler dissipation.
    stored=t.energy.sum()+t.process_zone_energy()
    assert work>=stored-1e-12 and work-stored<.01*work
    t.reset();assert np.all(t.damage==0) and np.all(t.traction==0)

def test_admittance_direction_limits_and_nan():
    c=Admittance(3,.01,.005,.002,.001)
    for _ in range(20):v=c.update(0,.01)
    assert 0<v<=.005
    for _ in range(20):v=c.update(8,.01)
    assert -.002<=v<0
    with pytest.raises(ValueError):c.update(float('nan'),.01)

def test_strict_agent_arguments():
    assert validate_choice({'skill':'observe'},['observe'])=='observe'
    for payload in [{'skill':'cut'},{'skill':'observe','code':'print(1)'},{'skill':'delete_files'},{}]:
        with pytest.raises(ValueError):validate_choice(payload,['observe'])

def test_unproject_center_and_axis():
    depth=np.ones((3,3));pts=unproject(np.array([[1,1],[2,1],[1,0]]),depth,90,[0,0,2],np.eye(3))
    assert np.allclose(pts[0],[0,0,1]);assert pts[1,0]>0 and pts[2,1]>0

def test_missing_marker_fails():
    with pytest.raises(ObservationError):estimate_marker(np.zeros((32,32,3)),np.ones((32,32)),45,[0,0,1],np.eye(3),0)

def test_config_validation():
    with pytest.raises(ValueError):LConfig(dt=-1).validate()
    with pytest.raises(ValueError):Config.load(None,typo=3)

def test_skin_never_bridges_seam():
    t=Tissue(LConfig())
    for side in (0,1):
        ids,faces=t.surface(side)
        assert faces.min()>=0 and faces.max()<len(ids)
        assert all((t.rest[i,1]<0)==(side==0) for i in ids)
