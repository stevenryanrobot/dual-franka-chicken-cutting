"""Isaac v2 planning model (no Isaac needed): arms-only copy of the MuJoCo
v2 scene used for planning / camera calibration / meat render bookkeeping."""
import sys
from pathlib import Path
import numpy as np
import mujoco as mj
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
from dualcut.config import Config
from dualcut.fillet_tissue import FilletTissue
from dualcut.simulation import Simulation
from dualcut.isaac import v2_model as vm


@pytest.fixture(scope='module')
def cfg():
    return Config(tissue_model='fillet', knife_model='knife6')


@pytest.fixture(scope='module')
def plan(cfg):
    t = FilletTissue(cfg)
    return (t,) + vm.planning_model(cfg, t)


def test_planning_model_is_scene_without_nodes(cfg, plan):
    t, m, d, root = plan
    assert m.nq == 14 and m.nu == 14
    assert not any(m.body(b).name.startswith('node_') for b in range(m.nbody))
    full = Simulation(cfg)
    for name in ('left_tool', 'right_tool', 'left_link7', 'right_hand'):
        a, b = m.body(name).id, full.model.body(name).id
        assert np.isclose(m.body_mass[a], full.model.body_mass[b])
        assert np.allclose(m.body_ipos[a], full.model.body_ipos[b]) and np.allclose(m.body_inertia[a], full.model.body_inertia[b])
    for name in ('right_tcp', 'right_wrist', 'left_tcp', 'left_wrist'):
        assert np.allclose(m.site_pos[m.site(name).id], full.model.site_pos[full.model.site(name).id])
    # same perception camera calibration
    cid, fid = m.camera('top').id, full.model.camera('top').id
    assert np.allclose(d.cam_xpos[cid], full.data.cam_xpos[fid]) and np.allclose(d.cam_xmat[cid], full.data.cam_xmat[fid])
    assert m.cam_fovy[cid] == full.model.cam_fovy[fid]
    # meat render meshes present (MeatRenderer bookkeeping)
    assert m.geom('meat_skin').id >= 0 and m.geom('meat_cut').id >= 0


def test_planning_fk_matches_full_scene(cfg, plan):
    t, m, d, root = plan
    full = Simulation(cfg)
    d.qpos[:] = full.data.qpos[np.r_[full.left.qidx, full.right.qidx]]; mj.mj_forward(m, d)
    for s in ('left_tcp', 'right_tcp', 'right_wrist'):
        assert np.allclose(d.site_xpos[m.site(s).id], full.data.site_xpos[full.model.site(s).id], atol=1e-12)


def test_collision_class_rule(cfg, plan):
    tissue, blade, robot, board, pad = vm.TISSUE_CLASS, (8, 21), (1, 31), (4, 31), (16, 31)
    assert not vm.collides(tissue, tissue) and not vm.collides(tissue, blade)
    assert vm.collides(tissue, robot) and vm.collides(tissue, board) and vm.collides(tissue, pad)
    assert vm.collides(blade, board) and vm.collides(robot, robot)
    t, m, d, root = plan
    classes = {(int(m.geom_contype[g]), int(m.geom_conaffinity[g])) for g in range(m.ngeom) if m.geom_contype[g] or m.geom_conaffinity[g]}
    assert classes == {robot, blade, board, pad}
    # the knife_6 visual mesh is never a collider
    g = m.geom('knife6_visual').id
    assert m.geom_contype[g] == 0 and m.geom_conaffinity[g] == 0


def test_textures_exist(plan):
    files = vm.texture_files(plan[3])
    assert {'wood_board', 'knife6_tex', 'chicken_surface', 'chicken_cut'} <= set(files)
    assert all(Path(f).exists() for f in files.values())
