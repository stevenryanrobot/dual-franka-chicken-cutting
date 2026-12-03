"""FK/Jacobian of dualcut.isaac.kinematics vs MuJoCo on the same Menagerie model.
Run with the project venv: .venv/bin/python -m pytest -q isaac/tests/test_kinematics.py"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / 'src'))
import numpy as np
import mujoco as mj
from dualcut.config import Config
from dualcut.tissue import Tissue
from dualcut.scene import build_scene
from dualcut.isaac.mjcf_arm import build_arm_mjcf
from dualcut.isaac.kinematics import PandaKinematics

def test_fk_and_jacobian_match_mujoco():
    cfg = Config(tissue_model='box', knife_model='box'); model = mj.MjModel.from_xml_string(build_scene(cfg, Tissue(cfg))); data = mj.MjData(model)
    rng = np.random.default_rng(0)
    for side, base_y in (('left', -.40), ('right', .40)):
        kin = PandaKinematics(build_arm_mjcf(side, cfg), base_pos=(0, base_y, 0))
        qadr = [model.jnt_qposadr[model.joint(f'{side}_joint{i}').id] for i in range(1, 8)]
        dadr = [model.jnt_dofadr[model.joint(f'{side}_joint{i}').id] for i in range(1, 8)]
        site = model.site(f'{side}_tcp').id
        for _ in range(20):
            q = rng.uniform(kin.low, kin.high); data.qpos[qadr] = q; mj.mj_forward(model, data)
            p, R = kin.fk(q)
            assert np.allclose(p, data.site_xpos[site], atol=1e-9)
            assert np.allclose(R, data.site_xmat[site].reshape(3, 3), atol=1e-9)
            jp = np.zeros((3, model.nv)); jr = np.zeros((3, model.nv)); mj.mj_jacSite(model, data, jp, jr, site)
            Jp, Jr = kin.jacobian(q)
            assert np.allclose(Jp, jp[:, dadr], atol=1e-9) and np.allclose(Jr, jr[:, dadr], atol=1e-9)
