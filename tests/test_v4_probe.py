"""v4 A1: vision_probe drag distance (fillet). Development seed 47000 (v4_w1 tuning range)."""
import os
os.environ.setdefault('MUJOCO_GL','egl')
import pytest
from dualcut.config import Config

def test_probe_defaults():
    c=Config()
    # v4 A1 candidate: the fillet probe drags 20 mm (v3: verify_probe_distance 10 mm); nothing else changed
    assert c.fl_probe_drag==pytest.approx(.020)
    assert c.verify_probe_distance==pytest.approx(.010)      # box model / v3 field unchanged
    assert c.fl_probe_regrip==0 and c.fl_probe_frames==0 and c.fl_probe_unload==0 and c.fl_probe_hold==pytest.approx(.3)
    assert c.verify_follow_ratio==pytest.approx(.03) and c.fl_verify_min_kerf==pytest.approx(.0025)   # thresholds unchanged

@pytest.mark.slow
@pytest.mark.render
def test_probe_drag_moves_pad_by_fl_probe_drag():
    from dualcut.simulation import Simulation
    from dualcut.skills import SkillExecutor
    from dualcut.v3.scenarios import train_overrides
    sim=Simulation(Config.load(**train_overrides(47000)));ex=SkillExecutor(sim,'rgbd','force')
    for sk in ('observe','stabilize','align','cut','retract'):
        r=ex.execute(sk);assert r.status=='OK',r.detail
    dec,info=ex.vision_probe()
    assert abs(info['pad_dy_m'])>.5*sim.cfg.fl_probe_drag and abs(info['pad_dy_m'])<1.1*sim.cfg.fl_probe_drag
    assert dec==sim.tissue.separated     # lab: TP on 47000
    sim.close()
