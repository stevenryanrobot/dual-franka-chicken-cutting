"""End-effector tools (knife, hold pad) and the cutting board.

knife_model='box' reproduces the first-round geometry exactly (legacy).
Tool-frame contract used by control/tissue code (do not change):
  body  '<prefix>tool' ; site '<prefix>tcp' at the tool frame origin;
  site '<prefix>wrist' at the flange (F/T sensors '<prefix>force/torque').
  Right tool frame: x = along the blade edge, y = blade normal,
  z = from the edge toward the spine. TCP = middle of the cutting edge.

knife_model='knife6': RoboCasa/Objaverse knife_6 chef knife (CC BY 4.0,
assets/knife6/) scaled 0.30, visual mesh only, rigidly bolted to the Franka
flange (ISO 9409-1-A50) by a primitive aluminium bracket; the Franka Hand
(gripper housing) is removed on both arms. Collision = thin primitive boxes.
Tool x points to the knife tip; the handle (and the flange) lie at -x.
The TCP is the middle of the working (flat) edge section: the edge is within
0.7 mm of z=0 over x in [-0.053, 0.053] m and rises toward the tip.
Constants below were measured from the mesh by diag/tools_measure_knife6.py.
"""
import xml.etree.ElementTree as ET
import numpy as np
from .config import ROOT

def fmt(a):return ' '.join(f'{float(v):.9g}' for v in np.asarray(a).ravel())

KNIFE6_DIR=ROOT/'assets/knife6'
TEXTURE_DIR=ROOT/'assets/textures'

# ---------------------------------------------------------------- knife_6
K6_SCALE=.30
# native mesh frame -> tool frame (rows: tool axes in native coords), incl. a
# 1.96 deg tilt about tool y so the working edge section is horizontal.
K6_MESH_R=[[0.034257,0.999413,0.0],[0.0,0.0,1.0],[0.999413,-0.034257,0.0]]
K6_MESH_POS=[-0.001849,0.0,0.0198]
# Lower envelope of the edge in the tool frame (x,z), heel -> tip, 5 mm.
K6_EDGE=((-0.05329,0.00082),(-0.04829,0.00040),(-0.04329,0.00023),(-0.03829,0.00012),(-0.03329,0.00004),(-0.02829,0.00001),(-0.02329,0.00000),(-0.01829,0.00002),(-0.01329,0.00004),(-0.00829,0.00005),(-0.00329,0.00005),(0.00171,0.00006),(0.00671,0.00008),(0.01171,0.00011),(0.01671,0.00015),(0.02171,0.00019),(0.02671,0.00024),(0.03171,0.00029),(0.03671,0.00035),(0.04171,0.00044),(0.04671,0.00056),(0.05171,0.00072),(0.05671,0.00095),(0.06171,0.00123),(0.06671,0.00156),(0.07171,0.00197),(0.07671,0.00246),(0.08171,0.00300),(0.08671,0.00362),(0.09171,0.00432),(0.09671,0.00509),(0.10171,0.00595),(0.10671,0.00693),(0.11171,0.00800),(0.11671,0.00922),(0.12171,0.01061),(0.12671,0.01211),(0.13171,0.01376),(0.13671,0.01566),(0.14171,0.01819),(0.14671,0.02129),(0.14772,0.02199))
K6_SPINE=((-0.05431,0.04191),(-0.04931,0.04174),(-0.04431,0.04150),(-0.03931,0.04125),(-0.03431,0.04101),(-0.02931,0.04077),(-0.02431,0.04054),(-0.01931,0.04031),(-0.01431,0.04009),(-0.00931,0.03987),(-0.00431,0.03964),(0.00069,0.03940),(0.00569,0.03915),(0.01069,0.03889),(0.01569,0.03864),(0.02069,0.03840),(0.02569,0.03815),(0.03069,0.03789),(0.03569,0.03760),(0.04069,0.03730),(0.04569,0.03701),(0.05069,0.03672),(0.05569,0.03644),(0.06069,0.03617),(0.06569,0.03589),(0.07069,0.03559),(0.07569,0.03525),(0.08069,0.03487),(0.08569,0.03440),(0.09069,0.03388),(0.09569,0.03327),(0.10069,0.03259),(0.10569,0.03186),(0.11069,0.03107),(0.11569,0.03022),(0.12069,0.02932),(0.12569,0.02837),(0.13069,0.02735),(0.13569,0.02629),(0.14069,0.02511),(0.14569,0.02350),(0.14825,0.02258))
K6_THICKNESS=.0028          # collision slab (mesh blade is 2.8 mm at the spine)
K6_HANDLE=((-0.1515,-0.0076,0.0185),(-0.0597,0.0076,0.0450))   # handle+bolster box
K6_SEGMENTS=(-0.0533,0.0525,0.1117,0.1477)   # blade collision boxes (heel..tip)
# Masses (kg), synthetic but typical: 8" chef knife ~0.22 kg; bracket
# (pocketed 6061 aluminium, Ø63 A50 adapter + post + clamp) ~0.15 kg.
K6_MASS=dict(blade=.13,handle=.09,flange=.05,post=.05,clamp=.05)
# Bracket geometry (tool frame). The clamp grips the handle at x=CLAMP_X;
# the flange sits FLANGE_H above the edge on a post swept by FLANGE_PITCH
# (rad; negative = post leans toward the tip, so the flange ends up at
# x=-0.048, z=0.160 and the wrist leans over the blade). Chosen by
# diag/tools_ik_reach.py: 100 % IK, no collisions on the cut workspace grid
# with the knife tip toward world +x (default tool rotation R=I).
CLAMP_X=-.106;CLAMP_HALF=.020;CLAMP_TOP=.060
FLANGE_H=.16;FLANGE_PITCH=np.radians(-30.)
FLANGE_R=.0315;FLANGE_T=.008;POST_HALF=(.012,.008)

# Left support plate (hold_pad): bottom face = left_tcp. Flange at
# (0, LEFT_OFFSET, LEFT_HEIGHT) in the left tool frame (round-1 pose: .18,.25).
PAD_HALF=(.045,.020,.005);LEFT_OFFSET=.18;LEFT_HEIGHT=.25
# Adapter clocking about the flange axis (only shifts left joint 7).
LEFT_CLOCK=np.pi/2

def edge_polyline():return np.array(K6_EDGE)
def spine_polyline():return np.array(K6_SPINE)

def blade_profile(cfg):
    """Blade shape in the right tool frame for the cutting model.

    edge: (k,2) polyline (x,z) heel -> tip, z=0 on the working section.
    spine_z: scalar spine height (max over the blade, conservative);
    spine: (k,2) polyline (x,z) of the spine; thickness: blade slab (m);
    x_min/x_max: extent of the edge along x.
    """
    if getattr(cfg,'knife_model','box')=='knife6':
        e=edge_polyline();s=spine_polyline()
        return dict(edge=e,spine_z=float(s[:,1].max()),spine=s,thickness=K6_THICKNESS,
                    x_min=float(e[0,0]),x_max=float(e[-1,0]),work=(-.053,.053))
    h=cfg.knife_half_length
    return dict(edge=np.array([[-h,0.],[h,0.]]),spine_z=.05,spine=np.array([[-h,.05],[h,.05]]),
                thickness=.002,x_min=-h,x_max=h,work=(-h,h))

# ---------------------------------------------------------------- helpers
def mat2quat(R):
    R=np.asarray(R,float);t=np.trace(R)
    if t>0:
        s=np.sqrt(t+1)*2;q=[.25*s,(R[2,1]-R[1,2])/s,(R[0,2]-R[2,0])/s,(R[1,0]-R[0,1])/s]
    else:
        i=int(np.argmax(np.diag(R)))
        if i==0:
            s=np.sqrt(1+R[0,0]-R[1,1]-R[2,2])*2;q=[(R[2,1]-R[1,2])/s,.25*s,(R[0,1]+R[1,0])/s,(R[0,2]+R[2,0])/s]
        elif i==1:
            s=np.sqrt(1+R[1,1]-R[0,0]-R[2,2])*2;q=[(R[0,2]-R[2,0])/s,(R[0,1]+R[1,0])/s,.25*s,(R[1,2]+R[2,1])/s]
        else:
            s=np.sqrt(1+R[2,2]-R[0,0]-R[1,1])*2;q=[(R[1,0]-R[0,1])/s,(R[0,2]+R[2,0])/s,(R[1,2]+R[2,1])/s,.25*s]
    q=np.array(q);return q/np.linalg.norm(q)*(1 if q[0]>=0 else -1)

def ry(a):
    c,s=np.cos(a),np.sin(a);return np.array([[c,0,s],[0,1,0],[-s,0,c]])

def _once(asset,tag,name,**attrs):
    if not any(e.get('name')==name for e in asset.findall(tag)):
        ET.SubElement(asset,tag,name=name,**attrs)

def _geom(parent,**kw):
    kw={k:(fmt(v) if not isinstance(v,str) else v) for k,v in kw.items()}
    return ET.SubElement(parent,'geom',**kw)

def _vis(parent,**kw):
    kw.setdefault('contype','0');kw.setdefault('conaffinity','0');kw.setdefault('group','2');kw.setdefault('mass','0')
    return _geom(parent,**kw)

def _col(parent,**kw):
    kw.setdefault('contype','1');kw.setdefault('conaffinity','31')
    return _geom(parent,**kw)

def _materials(asset):
    _once(asset,'material','tool_anodized',rgba='.10 .10 .11 1',specular='.45',shininess='.55',reflectance='.02')
    _once(asset,'material','tool_alu',rgba='.72 .74 .77 1',specular='.7',shininess='.8',reflectance='.05')
    _once(asset,'material','tool_screw',rgba='.30 .31 .33 1',specular='.8',shininess='.9')
    _once(asset,'material','tool_steel',rgba='.80 .82 .84 1',specular='.9',shininess='.85',reflectance='.12')
    _once(asset,'material','tool_rubber',rgba='.07 .07 .07 1',specular='.1',shininess='.1')

def strip_gripper(hand):
    """Flange mount: remove the Franka Hand housing geoms and its 0.73 kg."""
    for child in list(hand):
        if child.tag=='geom':hand.remove(child)
    inertial=hand.find('inertial')
    if inertial is not None:
        for k in ('mass','pos','diaginertia','fullinertia','quat'):inertial.attrib.pop(k,None)
        inertial.set('mass','0.001');inertial.set('pos','0 0 0');inertial.set('diaginertia','1e-7 1e-7 1e-7')

def flange_frame(clamp_top=None,height=None,pitch=None,clamp_x=None):
    """Flange point F and hand axes (columns) in the right tool frame."""
    height=FLANGE_H if height is None else height;pitch=FLANGE_PITCH if pitch is None else pitch
    clamp_x=CLAMP_X if clamp_x is None else clamp_x
    d=np.array([np.sin(pitch),0.,-np.cos(pitch)])           # hand z (flange -> tool)
    xh=np.array([np.cos(pitch),0.,np.sin(pitch)]);yh=np.cross(d,xh)
    C=np.array([clamp_x,0.,CLAMP_TOP if clamp_top is None else clamp_top])
    L=(height-C[2])/np.cos(pitch)
    F=C-L*d
    return F,np.c_[xh,yh,d],C,L

def _flange_disc(tool,prefix,F,R,mass):
    """ISO 9409-1-A50 adapter: Ø63 x 8 mm disc + 4 M6 socket heads on PCD 50."""
    d=R[:,2];q=fmt(mat2quat(R))
    _col(tool,name=prefix+'flange_adapter',type='cylinder',size=[FLANGE_R,FLANGE_T/2],pos=F+d*FLANGE_T/2,quat=q,material='tool_anodized',mass=str(mass))
    _vis(tool,name=prefix+'flange_ring',type='cylinder',size=[FLANGE_R+.0005,.0008],pos=F+d*.0008,quat=q,material='tool_alu')
    for k in range(4):
        a=np.pi/4+k*np.pi/2;p=F+d*(FLANGE_T+.0015)+.025*(np.cos(a)*R[:,0]+np.sin(a)*R[:,1])
        _vis(tool,name=f'{prefix}flange_screw_{k}',type='cylinder',size=[.005,.0015],pos=p,quat=q,material='tool_screw')

def _box_between(a,b,height,up):
    """Box whose bottom face spans chord a->b (x,z) and extends `height` up."""
    a=np.asarray(a,float);b=np.asarray(b,float);t=b-a;L=np.linalg.norm(t);t/=L
    n=np.array([-t[1],t[0]])
    if n[1]<0:n=-n
    c=(a+b)/2+n*height/2;phi=np.arctan2(t[1],t[0])
    return np.array([c[0],0.,c[1]]),ry(-phi),np.array([L/2,0.,height/2])

def blade_boxes():
    e=edge_polyline();s=spine_polyline();out=[]
    seg=K6_SEGMENTS
    for i in range(len(seg)-1):
        xa,xb=seg[i],seg[i+1]
        za=0. if i==0 else float(np.interp(xa,e[:,0],e[:,1]));zb=0. if i==0 else float(np.interp(xb,e[:,0],e[:,1]))
        xs=np.linspace(xa,xb,21);chord=za+(xs-xa)*(zb-za)/(xb-xa)
        phi=np.arctan2(zb-za,xb-xa)
        h=float(np.mean(np.interp(xs,s[:,0],s[:,1])-chord)*np.cos(phi))
        out.append(_box_between((xa,za),(xb,zb),h,1)+(xa,xb))
    return out

# ---------------------------------------------------------------- board
def add_board(cfg,asset,world):
    if getattr(cfg,'knife_model','box')!='knife6':
        ET.SubElement(world,'geom',name='board',type='box',size='.24 .23 .025',pos=fmt([cfg.center_x,0,cfg.table_z-.025]),rgba='.55 .39 .23 1',contype='4',conaffinity='31')
        return
    # Collision/support stays the identical box (hidden in group 3); a
    # chamfered, wood-textured visual slab with the same top height is drawn.
    ET.SubElement(world,'geom',name='board',type='box',size='.24 .23 .025',pos=fmt([cfg.center_x,0,cfg.table_z-.025]),rgba='.55 .39 .23 1',contype='4',conaffinity='31',group='3')
    ET.SubElement(asset,'texture',name='wood_board',type='2d',file=str(TEXTURE_DIR/'wood_board.png'))
    ET.SubElement(asset,'material',name='wood_board',texture='wood_board',specular='.12',shininess='.25',reflectance='.0')
    v,uv,f=board_mesh(.24,.23,.025,.004)
    ET.SubElement(asset,'mesh',name='board_visual',vertex=fmt(v),texcoord=fmt(uv),face=' '.join(map(str,np.ravel(f))))
    ET.SubElement(world,'geom',name='board_visual',type='mesh',mesh='board_visual',material='wood_board',pos=fmt([cfg.center_x,0,cfg.table_z-.025]),contype='0',conaffinity='0',group='2',mass='0')
    # Soft fill light from the operator side (no shadow), knife6 look only.
    ET.SubElement(world,'light',name='key_light',pos=fmt([cfg.center_x+.9,-.6,1.4]),dir=fmt(-np.array([.9,-.6,1.25])/np.linalg.norm([.9,-.6,1.25])),diffuse='.25 .24 .23',specular='.1 .1 .1',castshadow='false')

def board_mesh(a,b,h,c):
    """Box (half sizes a,b,h) with chamfer c on the top edges; per-face
    vertices (flat shading) and UVs (top: one texture; sides: grain along)."""
    top=h;mid=h-c;bot=-h
    V=[];UV=[];F=[]
    def quad(pts,uvs):
        k=len(V);V.extend(pts);UV.extend(uvs);F.extend([[k,k+1,k+2],[k,k+2,k+3]])
    u=lambda x,y:((x+a)/(2*a),(y+b)/(2*b))
    ti=[(-a+c,-b+c,top),(a-c,-b+c,top),(a-c,b-c,top),(-a+c,b-c,top)]
    quad(ti,[u(p[0],p[1]) for p in ti])
    to=[(-a,-b,mid),(a,-b,mid),(a,b,mid),(-a,b,mid)]
    bo=[(-a,-b,bot),(a,-b,bot),(a,b,bot),(-a,b,bot)]
    for i in range(4):
        j=(i+1)%4
        quad([to[i],to[j],ti[j],ti[i]],[u(*to[i][:2]),u(*to[j][:2]),u(*ti[j][:2]),u(*ti[i][:2])])
        quad([bo[i],bo[j],to[j],to[i]],[u(*bo[i][:2]),u(*bo[j][:2]),(u(*to[j][:2])[0],u(*to[j][:2])[1]+.02),(u(*to[i][:2])[0],u(*to[i][:2])[1]+.02)])
    quad([bo[3],bo[2],bo[1],bo[0]],[u(*p[:2]) for p in (bo[3],bo[2],bo[1],bo[0])])
    return np.array(V),np.array(UV),np.array(F)

# ---------------------------------------------------------------- tools
def add_tool(cfg,asset,hand,prefix,sensors):
    if getattr(cfg,'knife_model','box')=='knife6':
        strip_gripper(hand);_materials(asset)
        return add_knife6(cfg,asset,hand,sensors) if prefix=='right_' else add_support_plate(cfg,asset,hand,sensors)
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

def _attach(hand,prefix,F,R):
    """Tool body placed so that the flange point F (tool frame, hand axes R
    as columns in the tool frame) coincides with the hand origin."""
    Rt=np.asarray(R).T                        # tool orientation in hand frame
    return ET.SubElement(hand,'body',name=prefix+'tool',pos=fmt(-Rt@F),quat=fmt(mat2quat(Rt)))

def _sensors(tool,sensors,prefix,F,R):
    ET.SubElement(tool,'site',name=prefix+'tcp',pos='0 0 0',size='.003',rgba='0 0 0 0')
    ET.SubElement(tool,'site',name=prefix+'wrist',pos=fmt(F),quat=fmt(mat2quat(R)),size='.003',rgba='0 0 0 0')
    ET.SubElement(sensors,'force',name=prefix+'force',site=prefix+'wrist')
    ET.SubElement(sensors,'torque',name=prefix+'torque',site=prefix+'wrist')

def add_knife6(cfg,asset,hand,sensors):
    prefix='right_';m=K6_MASS
    _once(asset,'texture','knife6_tex',type='2d',file=str(KNIFE6_DIR/'visual/image0.png'))
    _once(asset,'material','knife6_mat',texture='knife6_tex',specular='.6',shininess='.6',reflectance='.08')
    _once(asset,'mesh','knife6_visual',file=str(KNIFE6_DIR/'visual/model_normalized_0.obj'),scale=fmt([K6_SCALE]*3),inertia='shell')
    F,R,C,L=flange_frame()
    tool=_attach(hand,prefix,F,R);_sensors(tool,sensors,prefix,F,R)
    # Visual knife (display only).
    _vis(tool,name='knife6_visual',type='mesh',mesh='knife6_visual',material='knife6_mat',
         pos=K6_MESH_POS,quat=fmt(mat2quat(K6_MESH_R)),group='2')
    # Collision blade: thin slabs following the edge (heel section flat at z=0).
    boxes=blade_boxes();areas=np.array([4*s[0]*s[2] for _,_,s,_,_ in boxes])
    names=['knife_blade','knife_blade_belly','knife_blade_tip']
    for (c,Rb,s,_,_),nm,a in zip(boxes,names,areas):
        _geom(tool,name=nm,type='box',pos=c,quat=fmt(mat2quat(Rb)),size=[s[0],K6_THICKNESS/2,s[2]],
              contype='8',conaffinity='21',group='3',rgba='.74 .79 .83 .5',mass=str(m['blade']*a/areas.sum()))
    lo,hi=np.array(K6_HANDLE)
    _col(tool,name='knife_handle',type='box',pos=(lo+hi)/2,size=(hi-lo)/2,group='3',rgba='.1 .1 .1 .5',mass=str(m['handle']))
    # Bracket: A50 adapter disc, post, handle clamp (aluminium, black anodized).
    _flange_disc(tool,prefix,F,R,m['flange'])
    d=R[:,2];a=F+d*FLANGE_T;b=C
    Rp=R;mid=(a+b)/2;half=np.linalg.norm(b-a)/2
    _col(tool,name='bracket_post',type='box',pos=mid,quat=fmt(mat2quat(Rp)),size=[POST_HALF[0],POST_HALF[1],half],material='tool_anodized',mass=str(m['post']))
    # foot plate where the post meets the clamp, and a collar under the adapter
    _vis(tool,name='bracket_foot',type='box',pos=C+np.array([0,0,.003]),size=[CLAMP_HALF+.003,.0135,.003],material='tool_alu')
    _vis(tool,name='bracket_collar',type='box',pos=a+d*.006,quat=fmt(mat2quat(R)),size=[POST_HALF[0]+.004,POST_HALF[1]+.004,.006],material='tool_alu')
    hx=CLAMP_HALF;top=CLAMP_TOP;bot=.0205
    _col(tool,name='bracket_clamp',type='box',pos=[CLAMP_X,0,(top+bot)/2],size=[hx,.0125,(top-bot)/2],group='3',rgba='.1 .1 .1 .5',mass=str(m['clamp']))
    # visual clamp: upper block, two cheeks, lower strap, 4 cap screws
    _vis(tool,name='clamp_upper',type='box',pos=[CLAMP_X,0,(top+.0455)/2],size=[hx,.0125,(top-.0455)/2],material='tool_anodized')
    for sy in (-1,1):
        _vis(tool,name=f'clamp_cheek_{"ab"[sy>0]}',type='box',pos=[CLAMP_X,sy*.0105,(.0455+.024)/2],size=[hx,.002,(.0455-.024)/2+.001],material='tool_anodized')
    _vis(tool,name='clamp_lower',type='box',pos=[CLAMP_X,0,(.024+bot)/2],size=[hx,.0125,(.024-bot)/2],material='tool_alu')
    for sx in (-1,1):
        for sy in (-1,1):
            _vis(tool,name=f'clamp_screw_{"ab"[sx>0]}{"ab"[sy>0]}',type='cylinder',pos=[CLAMP_X+sx*.012,sy*.0085,bot-.001],size=[.003,.0012],material='tool_screw')
    return tool

def add_support_plate(cfg,asset,hand,sensors):
    """Stainless press plate with a bent tube arm and rubber grip. The flat
    bottom box 'hold_pad' is the only contact geometry against the tissue."""
    prefix='left_'
    c,s=np.cos(LEFT_CLOCK),np.sin(LEFT_CLOCK)
    F=np.array([0.,LEFT_OFFSET,LEFT_HEIGHT])
    R=np.array([[1.,0,0],[0,-1,0],[0,0,-1]])@np.array([[c,-s,0],[s,c,0],[0,0,1]])   # hand axes in tool frame
    tool=_attach(hand,prefix,F,R);_sensors(tool,sensors,prefix,F,R)
    px,py,pz=PAD_HALF
    _geom(tool,name='hold_pad',type='box',pos=[0,0,pz],size=[px,py,pz],material='tool_steel',contype='16',conaffinity='31',friction='1.3 .01 .001',mass='.12')
    # raised rim + boss (visual)
    _vis(tool,name='pad_rib_a',type='box',pos=[0,py-.003,2*pz+.002],size=[px-.004,.003,.002],material='tool_steel')
    _vis(tool,name='pad_rib_b',type='box',pos=[0,-py+.003,2*pz+.002],size=[px-.004,.003,.002],material='tool_steel')
    _vis(tool,name='pad_boss',type='cylinder',pos=[0,0,2*pz+.004],size=[.011,.004],material='tool_steel')
    _flange_disc(tool,prefix,F,R,.05)
    # tube arm: stem up from the boss, diagonal toward the flange, vertical to it
    p0=np.array([0,0,2*pz+.006]);p1=np.array([0,0,.045]);p2=np.array([0,LEFT_OFFSET-.03,LEFT_HEIGHT-.095]);p3=F+R[:,2]*FLANGE_T
    _vis(tool,name=f'{prefix}arm_0',type='capsule',fromto=np.r_[p0,p1],size=[.008],material='tool_steel')
    for k,(a,b) in enumerate(((p1,p2),(p2,p3)),1):
        _col(tool,name=f'{prefix}arm_{k}',type='capsule',fromto=np.r_[a,b],size=[.008],material='tool_steel',mass='.03')
    g=p1+.25*(p2-p1);h=p1+.75*(p2-p1)
    _vis(tool,name='left_grip',type='capsule',fromto=np.r_[g,h],size=[.0115],material='tool_rubber')
    return tool
