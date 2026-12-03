from copy import deepcopy
import xml.etree.ElementTree as ET
import numpy as np
from .config import ROOT

def fmt(a):return ' '.join(f'{float(v):.9g}' for v in np.asarray(a).ravel())

def build_scene(cfg,tissue):
    source=ET.parse(ROOT/'assets/franka_emika_panda/panda.xml').getroot()
    root=ET.Element('mujoco',model='dual_franka_cutting')
    ET.SubElement(root,'compiler',angle='radian',autolimits='true',meshdir=str(ROOT/'assets/franka_emika_panda/assets'))
    ET.SubElement(root,'option',timestep=str(cfg.dt),integrator='implicitfast',solver='Newton',iterations='50',gravity='0 0 -9.81')
    vis=ET.SubElement(root,'visual'); ET.SubElement(vis,'global',offwidth=str(cfg.image_width),offheight=str(cfg.image_height))
    ET.SubElement(vis,'map',znear='0.001',zfar='10')
    default=deepcopy(source.find('default'));root.append(default)
    ET.SubElement(default,'geom',friction=f'{cfg.tissue_friction} 0.01 0.001',solref='.006 1',solimp='.95 .99 .001')
    asset=deepcopy(source.find('asset'));root.append(asset)
    world=ET.SubElement(root,'worldbody')
    ET.SubElement(world,'light',pos='.4 -.4 1.6',dir='0 0 -1',diffuse='.8 .8 .8')
    ET.SubElement(world,'light',pos='.4 .8 1.2',dir='0 0 -1',diffuse='.5 .5 .5')
    ET.SubElement(world,'geom',name='floor',type='plane',size='2 2 .1',pos='0 0 -.04',rgba='.86 .88 .90 1',contype='4',conaffinity='31')
    ET.SubElement(world,'geom',name='board',type='box',size='.24 .23 .025',pos=fmt([cfg.center_x,0,cfg.table_z-.025]),rgba='.55 .39 .23 1',contype='4',conaffinity='31')
    # Oblique calibrated workspace view avoids the wrist occluding a vertical
    # overhead view during cutting. The stable camera ID remains 'top'.
    cp=np.array([.9,.22,.45]);cz=cp-np.array([cfg.center_x,0,.14]);cz/=np.linalg.norm(cz)
    cx=np.cross([0,0,1],cz);cx/=np.linalg.norm(cx);cy=np.cross(cz,cx)
    ET.SubElement(world,'camera',name='top',pos=fmt(cp),xyaxes=fmt(np.r_[cx,cy]),fovy='45')
    # Camera looks toward workspace, frame x horizontal and y approximately up.
    p=np.array([1.35,-1.3,1.15]);look=np.array([cfg.center_x,0,.22]);z=(p-look)/np.linalg.norm(p-look)
    x=np.cross([0,0,1],z);x=x/np.linalg.norm(x);y=np.cross(z,x)
    ET.SubElement(world,'camera',name='overview',pos=fmt(p),xyaxes=fmt(np.r_[x,y]),fovy='46')
    actuators=ET.SubElement(root,'actuator');contact=ET.SubElement(root,'contact');sensors=ET.SubElement(root,'sensor')
    for prefix,base_y,tool_len in [('left_',-.40,.25),('right_',.40,.35)]:
        b=deepcopy(source.find('worldbody/body'))
        hand=next(e for e in b.iter('body') if e.get('name')=='hand')
        for child in list(hand):
            if child.tag=='body':hand.remove(child)
        for e in b.iter():
            if 'name' in e.attrib:e.set('name',prefix+e.get('name'))
            if e.tag=='geom' and e.get('class')=='collision':
                e.set('contype','1');e.set('conaffinity','31')
        b.set('pos',fmt([0,base_y,0])); world.append(b)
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
        for a in source.find('actuator'):
            if a.get('joint'):
                a=deepcopy(a);a.set('name',prefix+a.get('name'));a.set('joint',prefix+a.get('joint'))
                actuators.append(a)
        for ex in source.find('contact'):
            ex=deepcopy(ex)
            for k in ('body1','body2'):
                if ex.get(k):ex.set(k,prefix+ex.get(k))
            contact.append(ex)
    for i,p in enumerate(tissue.rest):
        b=ET.SubElement(world,'body',name=f'node_{i}',pos=fmt(p))
        ET.SubElement(b,'inertial',mass=str(cfg.mass/tissue.n),pos='0 0 0',diaginertia='1e-7 1e-7 1e-7')
        for k,axis in enumerate(np.eye(3)):
            ET.SubElement(b,'joint',name=f'node_{i}_{k}',type='slide',axis=fmt(axis),limited='false',damping='.001')
        ET.SubElement(b,'geom',name=f'tissue_{i}',type='sphere',size=str(cfg.node_radius),rgba='.9 .48 .47 1',group='3',contype='2',conaffinity='20',mass='0')
    for ix in range(cfg.nx):
        i=tissue.index[1,ix,cfg.ny_half//2,cfg.nz-1]
        b=next(e for e in world.findall('body') if e.get('name')==f'node_{i}')
        ET.SubElement(b,'geom',name=f'cut_marker_{ix}',type='sphere',pos='0 0 .0045',size='.003',rgba='0 .95 1 1',contype='0',conaffinity='0',mass='0')
    for side in (0,1):
        ids,faces=tissue.surface(side)
        skin=ET.SubElement(asset,'skin',name=f'tissue_skin_{side}',vertex=fmt(tissue.rest[ids]),face=' '.join(map(str,faces.ravel())),rgba='.93 .57 .52 1',inflate='.001',group='1')
        for k,i in enumerate(ids):
            ET.SubElement(skin,'bone',body=f'node_{i}',bindpos=fmt(tissue.rest[i]),bindquat='1 0 0 0',vertid=str(k),vertweight='1')
    return ET.tostring(root,encoding='unicode')
