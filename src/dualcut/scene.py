from copy import deepcopy
import xml.etree.ElementTree as ET
import numpy as np
from .config import ROOT
from . import tools

def fmt(a):return ' '.join(f'{float(v):.9g}' for v in np.asarray(a).ravel())

def build_scene(cfg,tissue):
    source=ET.parse(ROOT/'assets/franka_emika_panda/panda.xml').getroot()
    root=ET.Element('mujoco',model='dual_franka_cutting')
    ET.SubElement(root,'compiler',angle='radian',autolimits='true',meshdir=str(ROOT/'assets/franka_emika_panda/assets'))
    ET.SubElement(root,'option',timestep=str(cfg.dt),integrator='implicitfast',solver='Newton',iterations='50',gravity='0 0 -9.81')
    vis=ET.SubElement(root,'visual'); ET.SubElement(vis,'global',offwidth=str(cfg.image_width),offheight=str(cfg.image_height))
    ET.SubElement(vis,'map',znear='0.001',zfar='10')
    if getattr(cfg,'knife_model','box')=='knife6':ET.SubElement(vis,'quality',shadowsize='4096')
    default=deepcopy(source.find('default'));root.append(default)
    ET.SubElement(default,'geom',friction=f'{cfg.tissue_friction} 0.01 0.001',solref='.006 1',solimp='.95 .99 .001')
    asset=deepcopy(source.find('asset'));root.append(asset)
    world=ET.SubElement(root,'worldbody')
    ET.SubElement(world,'light',pos='.4 -.4 1.6',dir='0 0 -1',diffuse='.8 .8 .8')
    ET.SubElement(world,'light',pos='.4 .8 1.2',dir='0 0 -1',diffuse='.5 .5 .5')
    ET.SubElement(world,'geom',name='floor',type='plane',size='2 2 .1',pos='0 0 -.04',rgba='.86 .88 .90 1',contype='4',conaffinity='31')
    tools.add_board(cfg,asset,world)
    # Oblique calibrated workspace view avoids the wrist occluding a vertical
    # overhead view during cutting. The stable camera ID remains 'top'.
    cp=np.array([.9,.22,.45])
    if getattr(cfg,'tissue_model','box')=='fillet':
        # Steeper calibrated view for the domed fillet: from the round-1 pose
        # the dome hides ~12 mm of the far rim, biasing the markerless
        # centroid/chord by ~14 mm. Overridable for experiments.
        cp=np.array([cfg.fl_cam_x,cfg.fl_cam_y,cfg.fl_cam_z])
    cz=cp-np.array([cfg.center_x,0,.14]);cz/=np.linalg.norm(cz)
    cx=np.cross([0,0,1],cz);cx/=np.linalg.norm(cx);cy=np.cross(cz,cx)
    ET.SubElement(world,'camera',name='top',pos=fmt(cp),xyaxes=fmt(np.r_[cx,cy]),fovy='45')
    if getattr(cfg,'tissue_model','box')=='fillet':
        # Declared test disturbance: an opaque sheet 4 cm in front of the
        # perception camera lens (invisible unless the occlusion window is on;
        # rendering only, no contact).
        ET.SubElement(world,'geom',name='lens_occluder',type='box',size='.06 .06 .001',pos=fmt(cp-.04*cz),
                      xyaxes=fmt(np.r_[cx,cy]),rgba='.3 .3 .32 0',contype='0',conaffinity='0',group='2')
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
        tools.add_tool(cfg,asset,hand,prefix,sensors)
        for a in source.find('actuator'):
            if a.get('joint'):
                a=deepcopy(a);a.set('name',prefix+a.get('name'));a.set('joint',prefix+a.get('joint'))
                actuators.append(a)
        for ex in source.find('contact'):
            ex=deepcopy(ex)
            for k in ('body1','body2'):
                if ex.get(k):ex.set(k,prefix+ex.get(k))
            contact.append(ex)
    if getattr(cfg,'tissue_model','box')=='fillet':
        add_fillet(cfg,tissue,world,asset)
    else:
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


def add_fillet(cfg,tissue,world,asset):
    """Fillet nodes: point masses (lumped tet volume x density) with 3 slide
    joints and a small contact sphere for board/pad contact. Blade-node
    contact is NOT a MuJoCo contact (handled by the tissue model's one-sided
    blade-face penalty with equal/opposite reaction on the knife)."""
    for i,p in enumerate(tissue.rest):
        b=ET.SubElement(world,'body',name=f'node_{i}',pos=fmt(p))
        ET.SubElement(b,'inertial',mass=f'{tissue.node_mass[i]:.9g}',pos='0 0 0',diaginertia='1e-8 1e-8 1e-8')
        for k,axis in enumerate(np.eye(3)):
            ET.SubElement(b,'joint',name=f'node_{i}_{k}',type='slide',axis=fmt(axis),limited='false',damping='.0005')
        ET.SubElement(b,'geom',name=f'tissue_{i}',type='sphere',size=str(cfg.fl_node_radius),rgba='.9 .48 .47 1',group='3',contype='2',conaffinity='20',mass='0')
    # Preview skin: hi-res surface bound to the 4 nodes of its embedding tet
    # (barycentric weights; negative extrapolation weights clamped). Fixed
    # topology -> stretches across a cut; replaced by meatrender when present.
    if not getattr(cfg,'fillet_skin',0):
        # Cut-aware dynamic mesh (meatrender): hi-res surface embedded in the
        # tets, split along broken links, interior material on cut faces.
        from . import meatrender
        meatrender.add_assets(asset,tissue);meatrender.add_geoms(world,tissue)
    else:
        W=np.clip(tissue.embed_w,0,None);W/=W.sum(1,keepdims=True)
        skin=ET.SubElement(asset,'skin',name='fillet_skin',vertex=fmt(tissue.surf_v_rest),face=' '.join(map(str,tissue.surf_f.ravel())),rgba='.96 .74 .70 1',inflate='0',group='1')
        verts={}
        for v,(t,w) in enumerate(zip(tissue.embed_tet,W)):
            for node,wt in zip(tissue.tets[t],w):
                if wt>1e-6:verts.setdefault(int(node),[]).append((v,wt))
        for node,lst in sorted(verts.items()):
            ET.SubElement(skin,'bone',body=f'node_{node}',bindpos=fmt(tissue.rest[node]),bindquat='1 0 0 0',
                          vertid=' '.join(str(v) for v,_ in lst),vertweight=' '.join(f'{w:.6g}' for _,w in lst))
