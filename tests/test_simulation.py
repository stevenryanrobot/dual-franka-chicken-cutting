import numpy as np
import pytest
from dualcut.config import Config
from functools import partial
LConfig=partial(Config,tissue_model="box",knife_model="box")  # first-round (legacy) model
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor

@pytest.fixture
def sim():
    s=Simulation(LConfig());yield s;s.close()

@pytest.mark.integration
def test_static_scene_and_fixed_tools(sim):
    assert not sim.forbidden_contacts()
    q=sim.data.qpos.copy();sim.step_many(.25)
    assert np.linalg.norm(sim.data.qpos[:14]-q[:14])<.01
    assert sim.tissue.broken_fraction==0
    p,_=sim.nodes();assert p[:,2].min()>sim.cfg.table_z-.005

@pytest.mark.integration
def test_known_force_reaches_sensor(sim):
    sim.step_many(.4,extra_force=np.array([0,0,3.]))
    assert np.allclose(sim.contact_force(sim.right,False),[0,0,3.],atol=.15)

@pytest.mark.integration
def test_ik_is_private_and_unreachable_rejected(sim):
    old=sim.data.qpos.copy();_,ok=sim.right.solve([100,0,0],max_iter=40)
    assert not ok;assert np.array_equal(old,sim.data.qpos)

@pytest.mark.integration
def test_illegal_cut_is_rejected(sim):
    e=SkillExecutor(sim);r=e.execute('cut')
    assert r.status=='REJECTED' and e.state=='READY'

@pytest.mark.render
def test_rgbd_localization(sim):
    from dualcut.vision import observe
    a=observe(sim,'oracle');b=observe(sim,'rgbd')
    assert np.linalg.norm(np.array(a.center)-b.center)<.008
    assert abs(a.surface_z-b.surface_z)<.008

@pytest.mark.integration
def test_five_second_rest_does_not_fracture_or_drift(sim):
    p,_=sim.nodes();sim.step_many(5);q,v=sim.nodes()
    assert np.linalg.norm(q.mean(0)-p.mean(0))<.001
    assert np.max(np.abs(v))<.01
    assert sim.tissue.broken_fraction==0

@pytest.mark.integration
def test_rotated_sensor_force_and_offset_moment(sim):
    import mujoco as mj
    angle=.3;R=np.array([[np.cos(angle),-np.sin(angle),0],[np.sin(angle),np.cos(angle),0],[0,0,1]])
    pos,_=sim.right.pose();q,ok=sim.right.solve(pos,R,max_iter=300)
    assert ok
    sim.data.qpos[sim.right.qidx]=q;sim.right.command(q);mj.mj_forward(sim.model,sim.data)
    sim.last_knife=sim.right.pose()[0];sim.step_many(.5)
    sim.force_bias[sim.right.prefix]=sim.sensor_force_world(sim.right).copy()
    sim.torque_bias[sim.right.prefix]=sim.sensor_torque_world(sim.right).copy()
    force=np.array([1.2,-.6,2.]);sim.step_many(.5,extra_force=force)
    wrist=sim.data.site_xpos[sim.model.site('right_wrist').id]
    expected=np.cross(sim.data.xipos[sim.right.body]-wrist,force)
    assert np.allclose(sim.contact_force(sim.right,False),force,atol=.12)
    assert np.allclose(sim.contact_torque(sim.right),expected,atol=.025)

@pytest.mark.integration
def test_injected_board_collision_stops_at_physics_step(sim):
    from dualcut.simulation import SimulationError
    import mujoco as mj
    q,ok=sim.right.solve([sim.cfg.center_x,0,sim.cfg.table_z-.01],max_iter=300)
    assert ok
    # Deliberately corrupt execution state to exercise the physics watchdog.
    sim.data.qpos[sim.right.qidx]=q;sim.right.command(q);mj.mj_forward(sim.model,sim.data)
    with pytest.raises(SimulationError,match='FORBIDDEN_CONTACT'):sim.step_many(.02)

@pytest.mark.integration
def test_no_false_completion_from_elapsed_time(sim):
    e=SkillExecutor(sim);e.state='RETRACTED'
    result=e.execute('verify')
    assert result.status=='OK' and not e.verified and e.state=='RETRACTED'
    assert 'incomplete' in result.detail

@pytest.mark.integration
def test_overload_is_a_failed_skill_and_not_success(sim):
    e=SkillExecutor(sim)
    sim.step_many(.3,extra_force=[0,0,20])
    from dualcut.simulation import SimulationError
    with pytest.raises(SimulationError,match='OVERLOAD'):e.guard()
