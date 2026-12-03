"""Generate a single-arm Panda MJCF (Menagerie geometry/inertia) with the
tool rigidly mounted to the hand, for import into Isaac Sim.

The tool body is a jointless child of ``hand``; the Isaac MJCF importer turns
it into a separate link connected with a fixed joint (merge_fixed_joints is
disabled), so the incoming-joint wrench of the tool link is the wrist
force/torque measurement.  Geometry mirrors ``dualcut.scene.build_scene`` so
the two backends share kinematics and tool offsets.
"""
from copy import deepcopy
from pathlib import Path
import xml.etree.ElementTree as ET

from ..config import ROOT

PANDA = ROOT / 'assets/franka_emika_panda/panda.xml'

# (tool_len, pad/blade offset in hand frame) identical to scene.py
TOOLS = {'right': dict(tool_len=.35, offset_y=0.0), 'left': dict(tool_len=.25, offset_y=.18)}


def build_arm_mjcf(side, cfg, keep_visual=True, meshdir=None):
    meshdir = meshdir or str(ROOT / 'assets/franka_emika_panda/assets')
    src = ET.parse(PANDA).getroot()
    root = ET.Element('mujoco', model=f'panda_{side}')
    # The Isaac MJCF importer joins meshdir onto the MJCF file's directory even
    # when meshdir is absolute, so a relative path is written (see write_arm_mjcf).
    ET.SubElement(root, 'compiler', angle='radian', autolimits='true', meshdir=meshdir)
    default = deepcopy(src.find('default'))
    root.append(default)
    asset = deepcopy(src.find('asset'))
    root.append(asset)
    world = ET.SubElement(root, 'worldbody')
    b = deepcopy(src.find('worldbody/body'))
    hand = next(e for e in b.iter('body') if e.get('name') == 'hand')
    for child in list(hand):
        if child.tag == 'body':
            hand.remove(child)
    if not keep_visual:
        for body in b.iter('body'):
            for g in list(body):
                if g.tag == 'geom' and g.get('class') == 'visual':
                    body.remove(g)
    world.append(b)
    t = TOOLS[side]
    tl, oy = t['tool_len'], t['offset_y']
    tool = ET.SubElement(hand, 'body', name='tool', pos=f'0 {oy} {tl}', quat='0 1 0 0')
    ET.SubElement(tool, 'inertial', mass='.18', pos=f'0 {oy/2} {tl/2}', diaginertia='.0008 .0008 .0002')
    ET.SubElement(tool, 'site', name='tcp', pos='0 0 0', size='.003')
    ET.SubElement(tool, 'site', name='wrist', pos=f'0 {oy} {tl}', size='.003')
    shaft_start = .06 if side == 'right' else .025
    ET.SubElement(tool, 'geom', name='shaft', type='capsule',
                  fromto=f'0 0 {shaft_start} 0 {oy} {tl}', size='.009', rgba='.2 .25 .3 1', mass='0')
    if side == 'right':
        ET.SubElement(tool, 'geom', name='knife_blade', type='box', pos='0 0 .025',
                      size=f'{cfg.knife_half_length} .001 .025', rgba='.74 .79 .83 1', mass='0')
    else:
        ET.SubElement(tool, 'geom', name='hold_pad', type='box', pos='0 0 .005',
                      size='.070 .020 .005', rgba='.2 .25 .3 1', mass='0')
    act = ET.SubElement(root, 'actuator')
    for a in src.find('actuator'):
        if a.get('joint'):
            act.append(deepcopy(a))
    return ET.tostring(root, encoding='unicode')


def write_arm_mjcf(side, cfg, out_dir, keep_visual=True):
    import os
    out = Path(out_dir).resolve() / f'panda_{side}_tool.xml'
    out.parent.mkdir(parents=True, exist_ok=True)
    rel = os.path.relpath(ROOT / 'assets/franka_emika_panda/assets', out.parent)
    out.write_text(build_arm_mjcf(side, cfg, keep_visual, meshdir=rel))
    return out
