"""Annotate the Isaac Sim overview still (isaac/v2_overview_fig.py output)
with the same style as scripts/make_overview_figs.py. Anchors are the world
poses saved by the Isaac script (mirrored planning model at the measured Isaac
joint state); projection = pinhole of the Isaac camera (same pose/fovy).
Usage: PYTHONPATH=src python scripts/annotate_isaac_overview.py [--dir figs/overview]"""
import argparse,json,sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
import make_overview_figs as mf
from make_overview_figs import Ann,W,H,axes,draw_frustum

class Pinhole:
    def __init__(self,pos,R,fovy,size):
        self.pos=np.asarray(pos,float);self.R=np.asarray(R,float);self.w,self.h=size
        self.f=.5*self.h/np.tan(np.radians(fovy)/2)
    def proj(self,p):
        q=self.R.T@(np.asarray(p,float)-self.pos);z=-q[2]
        if z<=1e-6:return None
        return np.array([self.w/2+self.f*q[0]/z,self.h/2-self.f*q[1]/z])

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--dir',default=str(Path.home()/'Documents/chicken_cutting/figs/overview'))
    out=Path(ap.parse_args().dir);a_=json.load(open(out/'isaac_raw/isaac_overview_anchors.json'))
    from PIL import Image
    img=np.asarray(Image.open(out/'isaac_raw/isaac_overview_raw.png').convert('RGB'))
    c=a_['camera'];assert tuple(c['size'])==(W,H)
    v=Pinhole(c['pos'],c['R'],c['fovy'],c['size']);a=Ann(img)
    a.title('Isaac Sim 5.1 同角度总览（同一默认 v2 场景、同一技能序列 observe→stabilize→align，RGB-D）',
            f'标注点 = Isaac 测得关节角下的模型 site/body/geom 位姿（t = {a_["sim_time"]:.2f} s），用同一相机位姿/视场角的针孔模型投影')
    tc=a_['top_cam'];R=np.asarray(tc['R']);ty=np.tan(np.radians(tc['fovy'])/2);tx=ty*640/480;tz=.12
    pos=np.asarray(tc['pos']);rays=[R@np.array([sx*tx,sy*ty,-1.]) for sx,sy in ((-1,-1),(1,-1),(1,1),(-1,1))]
    ends=[pos+r*(tz-pos[2])/r[2] for r in rays]
    P=draw_frustum(a,v,pos,ends,(0,220,255,230),4);axes(a,v,pos,R,.07,('x','y','z(朝后)'))
    a.label(P,'感知 RGB-D 相机 “top”（进入控制）',(-40,0),(0,220,255,255),f'位置 ({pos[0]:.2f}, {pos[1]:.2f}, {pos[2]:.2f}) m，fovy {tc["fovy"]:.0f}°（与 MuJoCo 标定相同）')
    b=a_['bodies'];s=a_['sites'];g=a_['geoms']
    a.label(v.proj(np.asarray(b['left_link3'])+[0,0,.12]),'左臂 Franka Panda',(-60,0),(255,255,255,255))
    a.label(v.proj(np.asarray(b['right_link3'])+[0,0,.12]),'右臂 Franka Panda',(-60,0),(255,255,255,255))
    a.label(v.proj(g['knife_blade']),'右臂末端 = 菜刀 knife_6（A50 法兰支架）',(60,0),(255,214,0,255),'刃口中点 = right_tcp')
    a.label(v.proj(g['hold_pad']),'左臂末端 = 支撑压板',(-60,0),(255,214,0,255),'压板底面中心 = left_tcp')
    for side,cn,off in (('right','右',(60,0)),('left','左',(-60,0))):
        w=s[side+'_wrist'];axes(a,v,w['pos'],w['R'],.08)
        a.label(v.proj(w['pos']),f'{cn}腕六维力/力矩传感器（site {side}_wrist）',off,(120,255,120,255),'Isaac：PhysX 工具连杆入射关节力（法兰处固定关节），同样扣静止偏置')
    a.label(v.proj(a_['meat_center']),'鸡胸肉（334 个刚体颗粒 + FilletTissue）',(60,0),(255,160,160,255))
    a.label(v.proj([.65,-.2,.12]),'木纹砧板',(60,0),(255,255,255,255))
    axes(a,v,[0,0,0],np.eye(3),.15,w=7);a.label(v.proj([0,0,0]),'世界坐标系原点 (0, 0, 0)',(-60,0),(255,255,255,255))
    a.save(out/'5_isaac_overview.png');print('ok')

if __name__=='__main__':main()
