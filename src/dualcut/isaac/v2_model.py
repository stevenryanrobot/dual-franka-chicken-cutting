"""pxr-free helpers for the Isaac v2 port (knife_6 + FilletTissue).

The Isaac scene is generated from the *compiled* MuJoCo v2 scene, i.e. the
XML returned by ``dualcut.scene.build_scene(cfg, tissue)`` (tools.py knife_6
bracket / press plate / wood board, Menagerie Pandas), so geometry, masses,
inertias, joint ranges, actuator gains, tool frames (TCP, wrist sensor sites)
and contype/conaffinity classes are identical by construction.

``planning_model`` is that same scene with the tissue node bodies removed
(arms + tools + board + cameras + the pre-allocated meat render meshes).
It is used for
  * private IK / Jacobians / collision preflight (``dualcut.control.Arm`` and
    ``SkillExecutor.move`` run unchanged on it, exactly as in MuJoCo where
    they use ``plan_data``),
  * the camera calibration (pose/fovy of 'top'),
  * ``dualcut.meatrender.MeatRenderer`` bookkeeping (render mesh topology).
It is never stepped: Isaac/PhysX is the only dynamics.
"""
import xml.etree.ElementTree as ET

import numpy as np
import mujoco as mj

from ..scene import build_scene


def planning_xml(cfg, tissue):
    root = ET.fromstring(build_scene(cfg, tissue))
    world = root.find('worldbody')
    removed = 0
    for b in list(world):
        if b.tag == 'body' and b.get('name', '').startswith('node_'):
            world.remove(b); removed += 1
    if removed != tissue.n:
        raise ValueError(f'expected {tissue.n} node bodies, removed {removed}')
    return root


def texture_files(root):
    return {e.get('name'): e.get('file') for e in root.find('asset').iter('texture') if e.get('file')}


def planning_model(cfg, tissue):
    root = planning_xml(cfg, tissue)
    model = mj.MjModel.from_xml_string(ET.tostring(root, encoding='unicode'))
    data = mj.MjData(model)
    mj.mj_forward(model, data)
    return model, data, root


def look_at(pos, look, up=(0., 0., 1.)):
    """Camera axes (columns x, y, z; camera looks along -z, y up) as in
    MuJoCo xyaxes / USD camera convention."""
    pos = np.asarray(pos, float); cz = pos - np.asarray(look, float); cz /= np.linalg.norm(cz)
    cx = np.cross(up, cz); cx /= np.linalg.norm(cx); cy = np.cross(cz, cx)
    return np.stack([cx, cy, cz], axis=1)


def video_cameras(cfg):
    """Presentation cameras (display only) -- same placements as
    scripts/make_video_v2.py free cameras (MuJoCo default fovy 45)."""
    cx, tz = cfg.center_x, cfg.table_z
    return {
        # oblique overview
        'v2_over': (np.array([cx + .40, .26, tz + .30]), np.array([cx, 0., tz + .02]), 45.),
        # close-up of the knife entering the meat
        'v2_close': (np.array([cx + .17, .045, tz + .06]), np.array([cx, 0., tz + .012]), 45.),
        # Isaac video close-up: almost in the cut plane (seam ~ +x through
        # the centre; ~6 mm off-plane, low), so the blade is seen nearly
        # edge-on and the edge going into the meat / the opening kerf is visible
        'v2_edge': (np.array([cx + .15, .020, tz + .045]), np.array([cx, -.004, tz + .012]), 45.),
        # wider oblique overview incl. both arms
        'v2_wide': (np.array([cx + .75, -.55, tz + .55]), np.array([cx, 0., tz + .08]), 45.),
    }


def collides(a, b):
    """MuJoCo contype/conaffinity rule for two (contype, conaffinity) classes."""
    return bool((a[0] & b[1]) or (b[0] & a[1]))


# tissue node contact spheres in scene.add_fillet
TISSUE_CLASS = (2, 20)


def arm_bodies(model, side):
    pre = side + '_'
    return [b for b in range(model.nbody) if model.body(b).name.startswith(pre)]
