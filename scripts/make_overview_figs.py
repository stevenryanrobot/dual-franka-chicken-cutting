"""Annotated overview figures of the v2 scene (knife_6 + chicken breast, MuJoCo).

Rendering/annotation only - no physics or control code is changed. Every
annotation anchor is the projection of a real body/site/geom/camera pose of
the compiled model (data.xpos / site_xpos / geom_xpos / cam_xpos), using the
renderer's own camera (scene.camera after update_scene). The projection is
checked against a segmentation render (anchor pixel hits the labelled geom).

Usage: MUJOCO_GL=egl PYTHONPATH=src python scripts/make_overview_figs.py [--out DIR]
"""
import argparse,json
from pathlib import Path
import numpy as np,mujoco as mj
from PIL import Image,ImageDraw,ImageFont
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor
from dualcut import tools

W,H=2400,1350
FONT='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
FONTB='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'
def font(sz,bold=False):return ImageFont.truetype(FONTB if bold else FONT,sz,index=2)   # index 2 = SC

def free_cam(look,pos):
    cam=mj.MjvCamera();cam.type=mj.mjtCamera.mjCAMERA_FREE;d=np.asarray(pos,float)-np.asarray(look,float)
    cam.lookat[:]=look;cam.distance=float(np.linalg.norm(d))
    cam.azimuth=float(np.degrees(np.arctan2(-d[1],-d[0])));cam.elevation=float(-np.degrees(np.arcsin(d[2]/np.linalg.norm(d))))
    return cam

class View:
    """Render one camera and project world points with the same GL camera."""
    def __init__(self,sim,r,cam,opt=None):
        self.sim=sim;self.r=r
        if sim.meat is not None:sim.meat.update(r,sim.nodes()[0])
        r.update_scene(sim.data,camera=cam,scene_option=opt)
        # mono rendering uses the average of the two eye cameras (+-ipd/2)
        g=mj.mjv_averageCamera(r.scene.camera[0],r.scene.camera[1]);self.pos=np.array(g.pos);fwd=np.array(g.forward);up=np.array(g.up)
        self.R=np.stack([np.cross(fwd,up),up,fwd])          # rows: right, up, forward
        self.near=g.frustum_near;self.top=g.frustum_top;self.bot=g.frustum_bottom;self.ctr=g.frustum_center
        self.img=r.render().copy()
        r.enable_segmentation_rendering();self.seg=r.render().copy();r.disable_segmentation_rendering()
    def proj(self,p):
        q=self.R@(np.asarray(p,float)-self.pos);x,y,z=q
        if z<=1e-6:return None
        h=self.top-self.bot;w=h*W/H
        u=((x*self.near/z-self.ctr)/w+.5)*W;v=(self.top-y*self.near/z)/h*H
        return np.array([u,v])
    def hit(self,p,geom_ids):
        """True if the projected pixel (or a 5 px neighbourhood) shows one of geom_ids."""
        uv=self.proj(p)
        if uv is None:return False
        u,v=np.round(uv).astype(int);s=self.seg[max(0,v-5):v+6,max(0,u-5):u+6]
        return bool(np.isin(s[...,0][s[...,1]==mj.mjtObj.mjOBJ_GEOM],list(geom_ids)).any())

class Ann:
    def __init__(self,img):
        self.im=Image.fromarray(img).convert('RGBA');self.ov=Image.new('RGBA',self.im.size,(0,0,0,0));self.d=ImageDraw.Draw(self.ov)
        self.f=font(30);self.fs=font(24);self.boxes=[]
    def line(self,a,b,col,w=4):
        if a is None or b is None:return
        self.d.line([tuple(a),tuple(b)],fill=col,width=w)
    def arrow(self,a,b,col,w=6,head=18):
        if a is None or b is None:return
        a=np.asarray(a);b=np.asarray(b);self.d.line([tuple(a),tuple(b)],fill=col,width=w)
        v=b-a;L=np.linalg.norm(v)
        if L<1:return
        v/=L;n=np.array([-v[1],v[0]]);h=min(head,.45*L)
        self.d.polygon([tuple(b),tuple(b-h*v+.5*h*n),tuple(b-h*v-.5*h*n)],fill=col)
    def dot(self,p,col=(255,255,255,255),r=8):
        if p is None:return
        self.d.ellipse([p[0]-r,p[1]-r,p[0]+r,p[1]+r],fill=col,outline=(0,0,0,255),width=3)
    def label(self,p,text,off,col=(255,214,0,255),sub=None):
        """Queue a label; layout() puts it in the left (off[0]<0) or right
        column, stacked by anchor height, with a leader line to p."""
        if p is None:return
        self.boxes.append((np.asarray(p,float),text,sub,col,'L' if off[0]<0 else 'R'))
    def layout(self,top=120,gap=14,margin=24):
        for side in 'LR':
            items=sorted([b for b in self.boxes if b[4]==side],key=lambda b:b[0][1])
            sizes=[]
            for p,text,sub,col,_ in items:
                lines=[(text,self.f)]+([(sub,self.fs)] if sub else [])
                ws=[self.d.textbbox((0,0),t,font=f)[2] for t,f in lines];hs=[self.d.textbbox((0,0),t,font=f)[3] for t,f in lines]
                sizes.append((max(ws)+28,sum(hs)+18+6*(len(lines)-1),hs))
            ys=[];y=top
            for (p,*_),(bw,bh,_) in zip(items,sizes):
                y=max(y,p[1]-bh/2);ys.append(y);y+=bh+gap
            over=(ys[-1]+sizes[-1][1]-(H-margin)) if ys else 0
            if over>0:
                ys[-1]-=over
                for k in range(len(ys)-2,-1,-1):ys[k]=min(ys[k],ys[k+1]-sizes[k][1]-gap)
            for (p,text,sub,col,_),(bw,bh,hs),y0 in zip(items,sizes,ys):
                x0=margin if side=='L' else W-margin-bw
                ex=x0+bw if side=='L' else x0;ey=float(np.clip(p[1],y0+10,y0+bh-10))
                self.d.line([tuple(p),(ex,ey)],fill=(0,0,0,255),width=7);self.d.line([tuple(p),(ex,ey)],fill=col,width=3)
                self.d.rounded_rectangle([x0,y0,x0+bw,y0+bh],radius=10,fill=(20,20,24,225),outline=col,width=3)
                yy=y0+8
                for t,f,hh,c in zip([text]+([sub] if sub else []),[self.f,self.fs],hs,[(255,255,255,255),(200,200,205,255)]):
                    self.d.text((x0+14,yy),t,font=f,fill=c);yy+=hh+6
                self.dot(p,col,7)
    def title(self,text,sub=None):
        f=font(40,True);self.d.rectangle([0,0,W,64+(40 if sub else 0)],fill=(15,15,18,200))
        self.d.text((24,8),text,font=f,fill=(255,255,255,255))
        if sub:self.d.text((24,62),sub,font=self.fs,fill=(210,210,215,255))
    def legend(self,items,x,y):
        f=self.fs;rows=len(items);self.d.rounded_rectangle([x,y,x+560,y+20+40*rows],radius=10,fill=(20,20,24,215))
        for i,(col,t) in enumerate(items):
            self.d.rectangle([x+16,y+18+40*i,x+46,y+40+40*i],fill=col);self.d.text((x+60,y+12+40*i),t,font=f,fill=(255,255,255,255))
    def save(self,path):
        self.layout()
        Image.alpha_composite(self.im,self.ov).convert('RGB').save(path)

AX=[(230,40,40,255),(40,190,60,255),(50,110,255,255)]
def body_anchor(v,m,d,bname):
    """Centre of the link geom (of body bname) that projects inside the view, nearest the image centre."""
    b=m.body(bname).id;c=[]
    for i in np.flatnonzero(m.geom_bodyid==b):
        uv=v.proj(d.geom_xpos[i])
        if uv is not None and 150<uv[1]<H-40 and 40<uv[0]<W-40:c.append((np.linalg.norm(uv-[W/2,H/2]),uv))
    return min(c,key=lambda t:t[0])[1] if c else None

def axes(a,v,origin,R,L,labels=('x','y','z'),w=6):
    o=v.proj(origin)
    for k in range(3):
        e=v.proj(np.asarray(origin)+L*np.asarray(R)[:,k]);a.arrow(o,e,AX[k],w)
        if e is not None:a.d.text((e[0]+6,e[1]-16),labels[k],font=a.fs,fill=AX[k])

def cam_frustum(sim,name,plane_z=None,depth=.12):
    """World corners of a model camera's view pyramid (MuJoCo camera looks -z)."""
    m=sim.model;d=sim.data;i=m.camera(name).id;pos=d.cam_xpos[i].copy();R=d.cam_xmat[i].reshape(3,3)
    ty=np.tan(np.deg2rad(m.cam_fovy[i])/2);tx=ty*sim.cfg.image_width/sim.cfg.image_height
    rays=[R@np.array([sx*tx,sy*ty,-1.]) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    if plane_z is not None:ends=[pos+r*(plane_z-pos[2])/r[2] for r in rays]
    else:ends=[pos+r/np.linalg.norm(r)*depth for r in rays]
    return pos,R,ends

def draw_frustum(a,v,pos,ends,col,w=4):
    P=v.proj(pos);E=[v.proj(e) for e in ends]
    for e in E:a.line(P,e,col,w)
    for i in range(4):a.line(E[i],E[(i+1)%4],col,w)
    return P

def readme(out,sim,cfg,checks):
    m=sim.model;d=sim.data;f=lambda v,k=3:'('+', '.join(f'{x:.{k}f}' for x in v)+')'
    dt=cfg.dt;phys=round(1/dt);ctl=cfg.control_hz
    def tool_frame(tool,site):
        R=d.body(tool).xmat.reshape(3,3);return R.T@(d.site(site).xpos-d.body(tool).xpos)
    def geomrow(n):
        i=m.geom(n).id;sz=m.geom_size[i]
        dim=(f'盒 {2e3*sz[0]:.1f}×{2e3*sz[1]:.1f}×{2e3*sz[2]:.1f} mm' if m.geom_type[i]==mj.mjtGeom.mjGEOM_BOX else
             f'圆柱 Ø{2e3*sz[0]:.1f}×{2e3*sz[1]:.1f} mm' if m.geom_type[i]==mj.mjtGeom.mjGEOM_CYLINDER else f'胶囊 r {1e3*sz[0]:.1f}，半长 {1e3*sz[1]:.1f} mm')
        return f'`{n}`（{dim}，contype {m.geom_contype[i]} / conaffinity {m.geom_conaffinity[i]}）'
    coll=lambda body:[m.geom(i).name for i in np.flatnonzero(m.geom_bodyid==m.body(body).id) if m.geom_contype[i] or m.geom_conaffinity[i]]
    bp=tools.blade_profile(cfg)
    def cam(name):
        i=m.camera(name).id;R=d.cam_xmat[i].reshape(3,3);fwd=-R[:,2]
        return d.cam_xpos[i],fwd,m.cam_fovy[i]
    tp,tf,tfov=cam('top');op,of,ofov=cam('overview')
    L=[]
    L.append('# v2 场景：末端工具、力传感器、相机位置说明\n')
    L.append(f'由 `scripts/make_overview_figs.py` 生成（MuJoCo {mj.__version__}，默认配置 tissue_model={cfg.tissue_model}、knife_model={cfg.knife_model}、dt={dt*1e3:g} ms，seed {cfg.seed}）。表中数字均从编译后的模型（`data.xpos/site_xpos/cam_xpos`、`body_mass`、`geom_size`）和 `Config` 读取；姿态为 observe→stabilize→align 之后（压板已压住，刀在切线上方，t = {d.time:.2f} s）。世界坐标系：z 向上，砧板顶面 z = {cfg.table_z:.2f} m，鸡胸中心约 x = {cfg.center_x:.2f} m。所有物理参数为合成值。\n')
    L.append('## 图\n')
    for fn,t in (('1_overview.png','总览：两台 Franka、两个末端工具、两个腕部力/力矩传感器（三色坐标轴）、感知相机及视锥、展示相机、视频相机、世界原点'),
                 ('2a_right_tool_visual.png','右臂末端特写：link7、A50 法兰、30° 斜支架、夹块、刀柄、刀刃、刃口 TCP、腕部传感器 site'),
                 ('2b_right_tool_collision.png','同视角：视觉网格（半透明）vs 碰撞体（彩色）'),
                 ('3_left_tool.png','左臂末端特写：法兰、压板、握把、压板 TCP、腕部传感器 site'),
                 ('4_robot_view_rgb_depth.png','感知相机 RGB + 深度（伪彩色，单位 m），压板接触前用于定切线的那一帧'),
                 ('5_isaac_overview.png','Isaac Sim 同角度总览（见文末说明）')):L.append(f'- `{fn}`：{t}')
    e=checks.get('projection_vs_segmentation_centroid_px',{});best={}
    for k,val in e.items():n=k.split(':')[1];best[n]=min(best.get(n,1e9),val)
    L.append(f'\n标注位置校验：碰撞几何体中心的投影与分割图中该几何体可见像素质心的距离（2400×1350 图，取两个视角中较好的）：' + '，'.join(f'{n} {v:.0f} px' for n,v in best.items()) + '（详见 checks.json；数个 px 的偏差来自部分遮挡）。\n')
    L.append('## 传感器\n')
    L.append('| 名称 | 类型 | 挂在 | 测量什么 | 坐标系 | 偏置扣除 | 采样 |\n|---|---|---|---|---|---|---|')
    for side,cn in (('right','右'),('left','左')):
        sp=d.site(side+'_wrist').xpos;w=tool_frame(side+'_tool',side+'_wrist')
        for kind,what,q in (('force','三维力','力'),('torque','三维力矩','力矩')):
            bias=(sim.force_bias if kind=='force' else sim.torque_bias).get(side+'_',np.zeros(3))
            bs=f'偏置 {f(bias,4)} N' if kind=='force' else f'偏置 {f(1e3*bias,2)} mN·m'
            L.append(f'| `{side}_{kind}` | MuJoCo `{kind}` 传感器（{cn}腕六维力/力矩的{what}） | site `{side}_wrist`（body `{m.body(m.site_bodyid[m.site(side+"_wrist").id]).name}`，法兰面；当前世界位置 {f(sp)} m，工具系 {f(1e3*w,1)} mm） | 法兰以下工具（{m.body_mass[m.body(side+"_tool").id]:.2f} kg）与其父体之间的约束合{q}（工具重量 + 惯性 + 工具受到的外部接触{q}） | 原始值在 site 坐标系；`Simulation.sensor_{kind}_world` 用 site_xmat 转到世界系 | 初始化后静止 0.4 s 记录（世界系）{bs}，即工具重量{'（|F| '+format(np.linalg.norm(bias),'.4f')+' N）' if kind=='force' else '产生的力矩'}；`contact_{kind} = bias − R·raw`{'；可选高斯噪声 force_noise = '+str(cfg.force_noise)+' N' if kind=='force' else ''} | 每个物理步 {phys} Hz（过载保护每步检查）；控制器/日志 {ctl} Hz |')
    L.append('\n没有其他力传感器（腕部以外没有关节力矩或触觉传感器进入控制）。鸡胸的材料力、损伤等只给评估器和画图用，不进入控制。\n')
    L.append('## 相机\n')
    L.append('| 名字 | 位置 (m) | 朝向 | 分辨率 | 视场角 | 帧率 | 进入控制？ |\n|---|---|---|---|---|---|---|')
    L.append(f'| `top`（感知 RGB-D，模型内固定相机） | {f(tp)} | 光轴 {f(tf)}，对准 ({cfg.center_x:.2f}, 0.00, 0.14) | {cfg.image_width}×{cfg.image_height}，RGB + 深度（float，沿光轴距离，m） | 垂直 {tfov:.0f}° | {cfg.camera_hz} Hz（切割中）；observe/verify 时按需取帧 | **是**：无标记分割 + PCA 定切线、切割中滑移/横向检查、vision_probe 判分离 |')
    L.append(f'| `overview`（模型内固定相机） | {f(op)} | 光轴 {f(of)}，对准 ({cfg.center_x:.2f}, 0.00, 0.22) | {cfg.image_width}×{cfg.image_height}（离屏渲染） | 垂直 {ofov:.0f}° | 仅在保存报告帧时 | 否（`run.py` 报告图 final.png 用） |')
    tz=cfg.table_z;cx=cfg.center_x
    L.append(f'| 视频斜视相机（`make_video_v2.py` 自由相机，不在模型里） | ({cx+.30:.2f}, 0.21, {tz+.23:.2f})，随鸡胸缓慢平移 | 对准 ({cx:.2f}, 0.00, {tz+.02:.2f}) | 640×400 | 垂直 {m.vis.global_.fovy:.0f}° | 25 fps | 否（仅录像） |')
    L.append(f'| 视频近景相机（同上） | ({cx+.17:.2f}, 0.045, {tz+.06:.2f})，随鸡胸缓慢平移 | 对准 ({cx:.2f}, 0.00, {tz+.012:.3f}) | 640×400 | 垂直 {m.vis.global_.fovy:.0f}° | 25 fps | 否（仅录像） |')
    L.append(f'\n声明的测试扰动：`lens_occluder`（感知相机镜头前 4 cm 的不透明片，平时透明、无接触）只在遮挡扰动场景打开。\n')
    L.append('## 末端工具\n')
    rt=tool_frame('right_tool','right_wrist');lt=tool_frame('left_tool','left_wrist')
    ri=m.body_inertia[m.body('right_tool').id];li=m.body_inertia[m.body('left_tool').id]
    L.append('| | 右臂：菜刀 knife_6 + A50 法兰支架 | 左臂：支撑压板 |\n|---|---|---|')
    L.append(f'| 质量（body 合计） | {m.body_mass[m.body("right_tool").id]:.3f} kg（Franka Hand 外壳与质量已去掉，hand body {m.body_mass[m.body("right_hand").id]*1e3:.0f} g） | {m.body_mass[m.body("left_tool").id]:.3f} kg |')
    L.append(f'| 主惯量（kg·m²） | {f(ri,6)} | {f(li,6)} |')
    L.append(f'| 尺寸 | 视觉网格 knife_6 ×0.30（RoboCasa，CC BY 4.0），全长 {1e3*np.ptp(m.mesh_vert[m.mesh_vertadr[m.geom("knife6_visual").dataid[0]]:][:m.mesh_vertnum[m.geom("knife6_visual").dataid[0]]],0).max():.0f} mm；刃沿 x 从 {1e3*bp["x_min"]:.1f} 到 {1e3*bp["x_max"]:.1f} mm（长 {1e3*(bp["x_max"]-bp["x_min"]):.0f} mm），工作直段 {1e3*bp["work"][0]:.0f}…{1e3*bp["work"][1]:.0f} mm，刀背最高 {1e3*bp["spine_z"]:.1f} mm，刃厚 {1e3*bp["thickness"]:.1f} mm | 压板 {2e3*m.geom_size[m.geom("hold_pad").id][0]:.0f}×{2e3*m.geom_size[m.geom("hold_pad").id][1]:.0f}×{2e3*m.geom_size[m.geom("hold_pad").id][2]:.0f} mm（沿刀线×宽×厚） |')
    L.append(f'| TCP 定义 | site `right_tcp` = 工具系原点 = 刃口工作直段中点；工具系 x→刀尖、y = 刀面法向、z 由刃指向刀背；当前世界位置 {f(d.site("right_tcp").xpos)} m | site `left_tcp` = 压板底面中心；当前世界位置 {f(d.site("left_tcp").xpos)} m |')
    L.append(f'| 法兰（传感器 site）相对 TCP（工具系） | {f(1e3*rt,1)} mm | {f(1e3*lt,1)} mm |')
    L.append('| 碰撞体 | '+'；'.join(geomrow(n) for n in coll('right_tool'))+'。视觉网格 `knife6_visual` 只显示（contype 0，无质量） | '+'；'.join(geomrow(n) for n in coll('left_tool'))+'。加强筋、凸台、握把只显示 |')
    L.append('\n鸡胸的“被刀切”和刀侧面推开两半都不是 MuJoCo 碰撞，而是 FilletTissue 按刃口扫过的连接计算过程区力、按刀面计算单侧罚函数（作用力与反作用力加到节点和刀 body 上，腕部传感器因此测得切割阻力；见 VALIDATION.md）。\n')
    L.append('## Isaac Sim 同角度总览（5_isaac_overview.png）\n')
    L.append('由 `isaac/v2_overview_fig.py`（Isaac Sim 5.1.0，PhysX CPU，RTX 渲染）在同一默认配置上跑同一技能序列 observe→stabilize→align（RGB-D），用与图 1 相同的相机位姿与 45° 垂直视场角渲染 2400×1350 原图（`isaac_raw/isaac_overview_raw.png`）；'
             '`scripts/annotate_isaac_overview.py` 用 Isaac 测得关节角下的模型位姿（`isaac_raw/isaac_overview_anchors.json`）按同一针孔模型投影标注。Isaac 中的感知相机位姿/视场角与 MuJoCo 标定相同；'
             '腕部力/力矩来自 PhysX 工具连杆的入射关节力（法兰处固定关节），转到世界系后同样扣除静止偏置。Isaac 侧没有分割图校验，标注对齐靠目视（三色轴落在法兰、视锥落在砧板面）。两边的支撑力、肉的位置略有不同（独立物理引擎）。\n')
    return L

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',default=str(Path.home()/'Documents/chicken_cutting/figs/overview'))
    out=Path(ap.parse_args().out);out.mkdir(parents=True,exist_ok=True)
    cfg=Config();sim=Simulation(cfg);m=sim.model;d=sim.data
    ex=SkillExecutor(sim,'rgbd','force')
    # --- what the robot sees: the pre-contact RGB-D frame used for the cut line
    assert ex.execute('observe').status=='OK'
    rgb0=sim.render('top');dep0=sim.render('top',True);obs=ex.observation
    for k in ('stabilize','align'):assert ex.execute(k).status=='OK'   # working pose: pad pressing, knife above the cut line
    m.vis.global_.offwidth=W;m.vis.global_.offheight=H
    r=mj.Renderer(m,H,W);checks={}
    gid=lambda n:m.geom(n).id
    tz=cfg.table_z;cx=cfg.center_x
    site=lambda n:d.site(n).xpos.copy();smat=lambda n:d.site(n).xmat.reshape(3,3).copy()
    geom=lambda n:d.geom(n).xpos.copy();body=lambda n:d.body(n).xpos.copy()

    # ================= 1 overview =================
    v=View(sim,r,free_cam([.4,0,.4],[1.7,.6,1.2]));a=Ann(v.img)
    a.title('v2 场景总览（MuJoCo，knife_6 + 鸡胸，工作姿态：压板已压住、刀在切线上方）','所有标注点由模型 body/site/geom/camera 的真实坐标投影得到；三色箭头 = x 红 / y 绿 / z 蓝')
    # perception camera + frustum down to the board top
    pos,Rc,ends=cam_frustum(sim,'top',plane_z=tz)
    P=draw_frustum(a,v,pos,ends,(0,220,255,230),4)
    axes(a,v,pos,Rc,.07,('x','y','z(朝后)'))
    a.label(P,'感知 RGB-D 相机 “top”（进入控制）',(-40,-150),(0,220,255,255),
        f'位置 ({pos[0]:.2f}, {pos[1]:.2f}, {pos[2]:.2f}) m，fovy {m.cam_fovy[m.camera("top").id]:.0f}°，{cfg.image_width}×{cfg.image_height}，{cfg.camera_hz} Hz；线框 = 视锥到砧板面')
    # model overview camera (video/report only)
    pos2,R2,ends2=cam_frustum(sim,'overview',depth=.16);P2=v.proj(pos2)
    if P2 is not None and 0<=P2[0]<W and 0<=P2[1]<H:draw_frustum(a,v,pos2,ends2,(255,150,40,255),4)
    else:
        # outside this view: arrow along the real 3D direction from the meat toward the camera
        mc0=sim.nodes()[0].mean(0);u=(pos2-mc0)/np.linalg.norm(pos2-mc0)
        tail=v.proj(mc0+.30*u);P2=v.proj(mc0+.60*u);a.arrow(tail,P2,(255,150,40,255),9,34)
    a.label(P2,'展示相机 “overview”（在画面外，橙色箭头指向它）',(-60,0),(255,150,40,255),f'仅录像/报告用，不进入控制；位置 ({pos2[0]:.2f}, {pos2[1]:.2f}, {pos2[2]:.2f}) m，fovy {m.cam_fovy[m.camera("overview").id]:.0f}°')
    # free display cameras of the v2 videos (defined in scripts/make_video_v2.py, not in the model)
    for p,t,off in (([cx+.30,.21,tz+.23],'视频斜视相机（自由相机，仅录像用）',(260,-60)),([cx+.17,.045,tz+.06],'视频近景相机（自由相机，仅录像用）',(330,90))):
        a.label(v.proj(p),t,off,(255,150,40,255))
    # arms
    for side,off in (('left',(-60,-120)),('right',(-240,-60))):
        a.label(v.proj(body(side+'_link3')),('左' if side=='left' else '右')+'臂 Franka Panda',off,(255,255,255,255),
                f'基座 {side}_link0 ({body(side+"_link0")[0]:.2f}, {body(side+"_link0")[1]:.2f}, {body(side+"_link0")[2]:.2f}) m')
    a.label(v.proj(geom('knife_blade')),'右臂末端 = 菜刀 knife_6（A50 法兰支架）',(300,-120),(255,214,0,255),'刃口中点 = right_tcp')
    a.label(v.proj(geom('hold_pad')),'左臂末端 = 支撑压板',(-430,40),(255,214,0,255),'压板底面中心 = left_tcp')
    for side,off in (('right',(330,-30)),('left',(-380,-130))):
        p=site(side+'_wrist');axes(a,v,p,smat(side+'_wrist'),.08)
        a.label(v.proj(p),('右' if side=='right' else '左')+f'腕六维力/力矩传感器（site {side}_wrist）',off,(120,255,120,255),'法兰面处；坐标轴 = 传感器坐标系')
    a.label(v.proj([cx+.20,-.20,tz]),'木纹砧板（碰撞盒 board）',(250,170),(255,255,255,255),f'顶面 z = {tz:.2f} m')
    mc=sim.nodes()[0].mean(0);a.label(v.proj(mc),'鸡胸肉（334 节点四面体组织）',(280,230),(255,160,160,255))
    axes(a,v,[0,0,0],np.eye(3),.15,w=7);a.label(v.proj([0,0,0]),'世界坐标系原点 (0, 0, 0)',(-260,120),(255,255,255,255))
    checks['overview']={'knife_blade':v.hit(geom('knife_blade'),[gid('knife6_visual'),gid('knife_blade')]),
                        'hold_pad':v.hit(geom('hold_pad'),[gid('hold_pad'),gid('pad_rib_a'),gid('pad_rib_b'),gid('pad_boss')])}
    a.save(out/'1_overview.png')

    # ================= 2 right end effector close-up =================
    look=(site('right_wrist')+site('right_tcp'))/2+np.array([.0,0,-.01])
    cam=free_cam(look,look+np.array([.10,.40,.08]))
    def right_labels(a,v,collision=False):
        a.label(body_anchor(v,m,d,'right_link7'),'link7（Franka 第 7 连杆）',(-330,-80),(255,255,255,255))
        a.label(v.proj(geom('right_flange_ring')),'ISO 9409-1-A50 法兰盘',(-420,10),(255,214,0,255),'Ø63 × 8 mm，4×M6（PCD 50）')
        a.label(v.proj(geom('bracket_post')),'30° 斜支架杆',(-420,120),(255,214,0,255))
        a.label(v.proj(geom('clamp_upper')),'刀柄夹块',(-380,170),(255,214,0,255))
        hp=geom('knife_handle')+d.body('right_tool').xmat.reshape(3,3)[:,0]*-.03
        a.label(v.proj(hp),'刀柄',(-300,250),(255,214,0,255))
        tipx=float(tools.blade_profile(cfg)['x_max'])-.04;Rt=d.body('right_tool').xmat.reshape(3,3)
        a.label(v.proj(site('right_tcp')+Rt@np.array([tipx,0,.015])),'刀刃（knife_6 网格 ×0.30）',(220,-200),(255,214,0,255))
        a.label(v.proj(site('right_tcp')),'刃口 TCP（site right_tcp）',(300,150),(255,80,80,255),'刃口工作直段中点；工具系 x→刀尖、y=刀面法向、z 刃→背')
        axes(a,v,site('right_tcp'),smat('right_tcp'),.045)
        axes(a,v,site('right_wrist'),smat('right_wrist'),.05)
        a.label(v.proj(site('right_wrist')),'腕部力/力矩传感器（site right_wrist）',(330,-150),(120,255,120,255),'force/torque 传感器挂在此 site，法兰面')
    v=View(sim,r,cam);a=Ann(v.img);a.title('右臂末端特写：knife_6 + A50 法兰支架（视觉网格）');right_labels(a,v);a.save(out/'2a_right_tool_visual.png')
    checks['right_visual']={'tcp_near_blade':v.hit(site('right_tcp')+np.array([0,0,.004]),[gid('knife6_visual')]),'flange':v.hit(geom('right_flange_ring'),[gid('right_flange_ring'),gid('right_flange_adapter')])}
    # collision overlay
    rgba0=m.geom_rgba.copy();matid0=m.geom_matid.copy();opt=mj.MjvOption();opt.geomgroup[:]=1
    tool_ids=[i for i in range(m.ngeom) if m.geom_bodyid[i]==m.body('right_tool').id]
    col={'knife_blade':(1,.25,.1,.85),'knife_blade_belly':(1,.5,.1,.85),'knife_blade_tip':(1,.8,.1,.85),'knife_handle':(.2,.5,1,.7),
         'bracket_post':(.2,.85,.3,.7),'bracket_clamp':(.1,.7,.9,.7),'right_flange_adapter':(.9,.3,.9,.7)}
    for i in tool_ids:
        n=m.geom(i).name;m.geom_rgba[i]=col[n] if n in col else (*m.geom_rgba[i][:3],.18)
        if n=='knife6_visual':m.geom_matid[i]=-1;m.geom_rgba[i]=(.8,.8,.85,.22)
    v=View(sim,r,cam,opt);a=Ann(v.img)
    a.title('右臂末端：视觉网格（半透明）vs 碰撞体（彩色）','视觉网格 knife6_visual 只显示（contype=0，无质量）；接触只用下列碰撞盒（模型 group 3，平时不渲染）')
    lab={'knife_blade':('刃碰撞盒 1：根部直段',(260,-140)),'knife_blade_belly':('刃碰撞盒 2：刀腹',(280,-40)),'knife_blade_tip':('刃碰撞盒 3：刀尖',(200,80)),
         'knife_handle':('刀柄碰撞盒',(-330,180)),'bracket_post':('支架杆碰撞盒',(-380,60)),'bracket_clamp':('夹块碰撞盒',(-380,250)),'right_flange_adapter':('法兰盘碰撞柱',(-380,-60))}
    for n,(t,off) in lab.items():
        i=gid(n);s=m.geom_size[i];sub=(f'盒 {2*s[0]*1000:.1f} × {2*s[1]*1000:.1f} × {2*s[2]*1000:.1f} mm' if m.geom_type[i]==mj.mjtGeom.mjGEOM_BOX else f'圆柱 Ø{2*s[0]*1000:.0f} × {2*s[1]*1000:.0f} mm')
        a.label(v.proj(geom(n)),t,off,tuple(int(255*c) for c in col[n][:3])+(255,),sub)
    axes(a,v,site('right_tcp'),smat('right_tcp'),.045);a.save(out/'2b_right_tool_collision.png')
    checks['right_collision']={n:v.hit(geom(n),[gid(n)]) for n in col}
    m.geom_rgba[:]=rgba0;m.geom_matid[:]=matid0

    # ================= 3 left end effector close-up =================
    look=(site('left_wrist')+site('left_tcp'))/2+np.array([0,0,.03])
    v=View(sim,r,free_cam(look,look+np.array([.10,-.58,.05])));a=Ann(v.img);a.title('左臂末端特写：支撑压板')
    a.label(body_anchor(v,m,d,'left_link7'),'link7（Franka 第 7 连杆）',(-260,-60),(255,255,255,255))
    a.label(v.proj(geom('left_flange_ring')),'ISO 9409-1-A50 法兰盘',(-420,40),(255,214,0,255))
    a.label(v.proj(geom('left_grip')),'黑色橡胶握把（弯管臂）',(330,-40),(255,214,0,255))
    a.label(v.proj(geom('hold_pad')+np.array([0,0,.006])),'不锈钢压板（碰撞盒 hold_pad）',(-430,-20),(255,214,0,255),
            f'{2*m.geom_size[gid("hold_pad")][0]*1000:.0f} × {2*m.geom_size[gid("hold_pad")][1]*1000:.0f} × {2*m.geom_size[gid("hold_pad")][2]*1000:.0f} mm')
    axes(a,v,site('left_tcp'),smat('left_tcp'),.04)
    a.label(v.proj(site('left_tcp')),'压板 TCP（site left_tcp）',(330,120),(255,80,80,255),'压板底面中心')
    axes(a,v,site('left_wrist'),smat('left_wrist'),.05)
    a.label(v.proj(site('left_wrist')),'腕部力/力矩传感器（site left_wrist）',(330,-170),(120,255,120,255),'法兰面')
    checks['left']={'hold_pad':v.hit(geom('hold_pad'),[gid('hold_pad'),gid('pad_rib_a'),gid('pad_rib_b'),gid('pad_boss')])}
    a.save(out/'3_left_tool.png')
    # projection validation: geom centre projection vs segmentation centroid,
    # in a view with the display-only meshes (group 2) hidden
    look=(site('right_wrist')+site('left_tcp'))/2;opt=mj.MjvOption();opt.geomgroup[:]=0;opt.geomgroup[[0,1,3]]=1
    errs={}
    for camname,cam in (('oblique',free_cam(look,look+np.array([.5,.35,.25]))),('side',free_cam(look,look+np.array([.05,.65,.10])))):
        v=View(sim,r,cam,opt)
        for n in ('knife_blade','knife_blade_belly','knife_blade_tip','knife_handle','bracket_post','bracket_clamp','right_flange_adapter','hold_pad','left_flange_adapter'):
            i=gid(n);ys,xs=np.nonzero((v.seg[...,0]==i)&(v.seg[...,1]==mj.mjtObj.mjOBJ_GEOM))
            if len(xs)>200:errs[f'{camname}:{n}']=round(float(np.linalg.norm(v.proj(geom(n))-[xs.mean(),ys.mean()])),1)
    checks['projection_vs_segmentation_centroid_px']=errs
    r.close()

    # ================= 4 robot view: RGB + depth =================
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    from matplotlib import font_manager
    font_manager.fontManager.addfont(FONT);fp=font_manager.FontProperties(fname=FONT)
    plt.rcParams['font.family']=fp.get_name();plt.rcParams['axes.unicode_minus']=False
    fig,ax=plt.subplots(1,2,figsize=(19.2,7.6),dpi=130,gridspec_kw={'wspace':.08})
    ax[0].imshow(rgb0);ax[0].set_title(f'感知相机 “top” RGB（{cfg.image_width}×{cfg.image_height}，t = {obs.timestamp:.2f} s，压板接触前，用于定切线）',fontsize=15)
    dm=dep0
    im=ax[1].imshow(dm,cmap='turbo');ax[1].set_title('同一帧深度图（沿相机光轴的距离，伪彩色）',fontsize=15)
    cb=fig.colorbar(im,ax=ax[1],fraction=.036,pad=.02);cb.set_label('深度 / m',fontsize=14)
    for x in ax:x.set_xlabel('u / 像素');x.set_ylabel('v / 像素')
    fig.suptitle(f'机器人看到的画面：感知 RGB-D 相机 “top”，位置 ({cfg.fl_cam_x:.2f}, {cfg.fl_cam_y:.2f}, {cfg.fl_cam_z:.2f}) m，fovy 45°，{cfg.camera_hz} Hz',fontsize=18)
    fig.savefig(out/'4_robot_view_rgb_depth.png',bbox_inches='tight',facecolor='white');plt.close(fig)
    json.dump({'projection_checks_segmentation':checks,'state':'after observe/stabilize/align (rgbd), seed %d'%cfg.seed,
               'sim_time_s':float(d.time),'depth_range_m':[float(dm.min()),float(dm.max())]},open(out/'checks.json','w'),indent=1)
    L=readme(out,sim,cfg,checks);(out/'README.md').write_text('\n'.join(L)+'\n')
    print(json.dumps(checks))

if __name__=='__main__':main()
