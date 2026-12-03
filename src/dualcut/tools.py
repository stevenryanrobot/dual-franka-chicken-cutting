"""End-effector tools (knife, hold pad) and the cutting board.

knife_model='box' reproduces the first-round geometry exactly (legacy).
Tool-frame contract used by control/tissue code (do not change):
  body  '<prefix>tool' ; site '<prefix>tcp' at the tool frame origin;
  site '<prefix>wrist' at the flange (F/T sensors '<prefix>force/torque').
  Right tool frame: x = along the blade edge, y = blade normal,
  z = from the edge toward the spine. TCP = middle of the cutting edge.
"""
import xml.etree.ElementTree as ET
import numpy as np

def fmt(a):return ' '.join(f'{float(v):.9g}' for v in np.asarray(a).ravel())

def add_board(cfg,asset,world):
    ET.SubElement(world,'geom',name='board',type='box',size='.24 .23 .025',pos=fmt([cfg.center_x,0,cfg.table_z-.025]),rgba='.55 .39 .23 1',contype='4',conaffinity='31')

def add_tool(cfg,asset,hand,prefix,sensors):
    tool_len=.25 if prefix=='left_' else .35
    offset_y=.18 if prefix=='left_' else 0.
    tool=ET.SubElement(hand,'body',name=prefix+'tool',pos=f'0 {offset_y} {tool_len}',quat='0 1 0 0')
    ET.SubElement(tool,'inertial',mass='.18',pos=f'0 {offset_y/2} {tool_len/2}',diaginertia='.0008 .0008 .0002')
    ET.SubElement(tool,'site',name=prefix+'tcp',pos='0 0 0',size='.003',rgba='0 0 0 0')
    ET.SubElement(tool,'site',name=prefix+'wrist',pos=f'0 {offset_y} {tool_len}',size='.003',rgba='0 0 0 0')
    ET.SubElement(sensors,'force',name=prefix+'force',site=prefix+'wrist')
    ET.SubElement(sensors,'torque',name=prefix+'torque',site=prefix+'wrist')
    shaft_start=.06 if prefix=='right_' else .025
    ET.SubElement(tool,'geom',name=prefix+'shaft',type='capsule',fromto=f'0 0 {shaft_start} 0 {offset_y} {tool_len}',size='.009',rgba='.2 .25 .3 1',contype='1',conaffinity='31',mass='0')
    if prefix=='right_':
        ET.SubElement(tool,'geom',name='knife_blade',type='box',pos='0 0 .025',size=f'{cfg.knife_half_length} .001 .025',rgba='.74 .79 .83 1',contype='8',conaffinity='21',mass='0')
    else:
        ET.SubElement(tool,'geom',name='hold_pad',type='box',pos='0 0 .005',size='.070 .020 .005',rgba='.2 .25 .3 1',contype='16',conaffinity='31',friction='1.3 .01 .001',mass='0')
    return tool
