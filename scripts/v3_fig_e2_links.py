"""E2: material-link schematic from REAL mesh/episode data + annotations.

Data: data_v3/w3_figs/e3_P1_normal/state.npz written by scripts/v3_fig_e3_render.py
(FilletTissue of the replayed SM episode P1_normal: edges, rest coordinates,
fibre alignment, link stiffness k and Gc, damage per frame).

  .venv/bin/python scripts/v3_fig_e2_links.py  -> figs/v3/E2_material_links.{png,svg,pdf}
"""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from v3_fig_common import setup_font,save,check_text_overlap,INK,MUTED

SRC=Path.home()/'Documents/chicken_cutting/data_v3/w3_figs/e3_P1_normal'

def comps(n,edges,alive,mass):
    a,b=edges[alive].T;g=coo_matrix((np.ones(len(a)),(a,b)),shape=(n,n))
    k,lab=connected_components(g,directed=False);frac=np.bincount(lab,weights=mass,minlength=k)/mass.sum()
    return k,lab,frac

def main():
    setup_font();z=np.load(SRC/'state.npz');info=json.loads((SRC/'done.json').read_text())
    E=z['edges'];X=z['local_rest']*1000;D=z['damage'];cosf=z['cos_fiber'];fib=z['fiber_local'];t=z['t'];k=z['k'];gc=z['gc']
    n=len(X);final=D[-1];broken=final>=1;mass=z['node_mass']
    P=lambda Q:np.stack([Q[...,1],Q[...,0]],-1)       # plot: long axis (local y) horizontal, local x vertical
    fig=plt.figure(figsize=(17,9.6));fig.patch.set_facecolor('white')
    fig.suptitle('材料连接模型：四面体边 = 可损伤连接（真实网格与真实回合数据 + 示意标注）',fontsize=18,fontweight='bold',color=INK,y=.975)
    fig.text(.5,.93,f'网格 fillet_v1（P1 回放，缩放后）：{n} 节点、{len(E)} 条连接；本回合切断 {int(broken.sum())} 条（{100*broken.mean():.1f}%）',
             ha='center',fontsize=12.5,color=MUTED)
    # ---------- A: real mesh top view, coloured by fibre alignment, broken links red
    ax=fig.add_axes([.03,.36,.55,.53]);ax.set_aspect('equal');ax.axis('off')
    seg=P(X[E]);c2=cosf**2
    top=np.argsort(X[E].mean(1)[:,2])        # draw low links first
    lc=LineCollection(seg[top],colors=plt.cm.Blues(.25+.6*c2[top]),linewidths=.55,zorder=1);ax.add_collection(lc)
    ax.add_collection(LineCollection(seg[broken],colors='#d62728',linewidths=1.6,zorder=3))
    # fibre direction field (local frame, from FilletTissue.fiber_local_at = the model's own rule)
    gy,gx=np.meshgrid(np.linspace(X[:,1].min()+12,X[:,1].max()-12,9),np.linspace(X[:,0].min()+10,X[:,0].max()-10,4))
    from dualcut.config import Config
    fan=Config.load().fl_fiber_fan
    vx=fan*gx/40.;vy=np.ones_like(gx);nn=np.hypot(vx,vy)
    ax.quiver(gy,gx,vy/nn,vx/nn,color='#2a6e3f',scale=26,width=.0028,headwidth=4,zorder=4,alpha=.9)
    ax.plot([0,0],[X[:,0].min()-8,X[:,0].max()+8],ls='--',color='#444',lw=1.2,zorder=2)
    ax.text(0,X[:,0].max()+12,'目标切线（平面形心，局部 y = 0）',ha='center',fontsize=11,color='#333')
    ax.set_xlim(X[:,1].min()-6,X[:,1].max()+6);ax.set_ylim(X[:,0].min()-20,X[:,0].max()+24)
    ax.text(X[:,1].min(),X[:,0].min()-14,'左端（厚端，压板侧）',fontsize=11,color=MUTED,ha='left')
    ax.text(X[:,1].max(),X[:,0].min()-14,'右端（薄端）',fontsize=11,color=MUTED,ha='right')
    ax.set_title('A  真实网格俯视（静止局部坐标，单位 mm）',fontsize=13.5,loc='left',color=INK,pad=6)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([],[],color=plt.cm.Blues(.85),lw=2,label='连接（越深越平行于纤维）'),Line2D([],[],color='#d62728',lw=2.5,label='本回合被刀切断的连接'),
                       Line2D([],[],color='#2a6e3f',marker='>',lw=1.5,label='纤维方向（模型规则，扇形展开）')],
              loc='upper left',bbox_to_anchor=(0,-.01),ncol=3,fontsize=10.5,frameon=False)
    # ---------- B: damage only where the blade swept: broken links vs time
    axb=fig.add_axes([.06,.08,.5,.17])
    nb=z['broken'];axb.plot(t,nb,color='#d62728',lw=2)
    for e in info['events']:
        if e['skill']=='cut':axb.axvspan(e['t_start'],e['t_end'],color='#f7d2d0',lw=0,zorder=0)
    ce=[e for e in info['events'] if e['skill']=='cut'][0]
    axb.text(ce['t_start']+.3,nb.max()*.85,'切割技能\n（刀在肉里）',ha='left',va='center',fontsize=10.5,color='#a33')
    axb.set_xlabel('仿真时间 (s)',fontsize=11);axb.set_ylabel('已断连接数',fontsize=11);axb.tick_params(labelsize=10)
    axb.set_xlim(0,t[-1]);axb.set_title('B  损伤只在刀刃扫过时累积（刀外的连接不断）',fontsize=13,loc='left',color=INK)
    # ---------- C: one tetrahedron = 6 links (schematic)
    axc=fig.add_axes([.62,.58,.17,.29]);axc.axis('off');axc.set_xlim(-.15,1.15);axc.set_ylim(-.2,1.15)
    V=np.array([[.05,.08],[.95,.18],[.5,1.],[.6,.45]])
    pairs=[(0,1),(0,2),(1,2),(0,3),(1,3),(2,3)]
    for i,(a,b) in enumerate(pairs):
        p0,p1=V[a],V[b];s=np.linspace(0,1,40);d=p1-p0;nrm=np.array([-d[1],d[0]])/np.linalg.norm(d)
        zz=.025*np.sin(s*np.pi*10)*((s>.25)&(s<.75))
        q=p0+np.outer(s,d)+np.outer(zz,nrm)
        if i==4:
            axc.plot(q[:14,0],q[:14,1],color='#d62728',lw=1.8);axc.plot(q[26:,0],q[26:,1],color='#d62728',lw=1.8)
            m=p0+.5*d;axc.text(m[0]+.02,m[1]-.02,'×',fontsize=16,color='#d62728',ha='center',va='center',fontweight='bold')
            axc.annotate('断开（D = 1）',(m[0]+.03,m[1]-.05),xytext=(.78,-.12),fontsize=10.5,color='#d62728',ha='center',
                         arrowprops=dict(arrowstyle='-',color='#d62728',lw=.8))
        else:axc.plot(q[:,0],q[:,1],color='#2563a8',lw=1.5)
    axc.scatter(V[:,0],V[:,1],s=90,color='#e8a0a0',edgecolor='#7a2b2b',zorder=5)
    axc.set_title('C  一个四面体 = 6 根连接',fontsize=13,loc='left',color=INK)
    fig.text(.80,.83,'每根连接：\n• 弹簧刚度 k、阻尼 c\n• 临界能 E_c = Gc · A_link\n• 损伤 D = 累积断裂功 / E_c\n• D 达到 1 → 连接断开\n• 只有穿过刀平面、位于\n  刃口过程区内的连接做功',
             fontsize=11.2,color=INK,va='top',linespacing=1.5)
    # ---------- D: anisotropy from the real link values
    axd=fig.add_axes([.645,.40,.32,.15])
    th=np.degrees(np.arccos(np.clip(cosf,0,1)));o=np.argsort(th)
    axd.plot(th[o],k[o]/k.min(),color='#2563a8',lw=2.2,label=f'刚度 k（沿纤维 ×{k.max()/k.min():.1f}）')
    axd.plot(th[o],gc[o]/gc.min(),color='#c0392b',lw=2.2,label=f'断裂能 Gc（沿纤维 ×{gc.max()/gc.min():.1f}）')
    axd.set_xlabel('连接与纤维的夹角 (°)',fontsize=11);axd.set_ylabel('相对横纤维',fontsize=11);axd.tick_params(labelsize=10)
    axd.set_xlim(0,90);axd.set_ylim(.8,3.3);axd.legend(fontsize=10,frameon=False,loc='upper right')
    axd.set_title('D  纤维各向异性（合成值，按本网格 2121 根连接实算）',fontsize=13,loc='left',color=INK)
    # ---------- E: union-find separation, real final state
    axe=fig.add_axes([.645,.04,.32,.19]);axe.set_aspect('equal');axe.axis('off')
    kc,lab,frac=comps(n,E,~broken,mass);order=np.argsort(-frac);cols=['#4c8bd6','#e59a3a','#8c8c8c','#59a14f']
    for r,ci in enumerate(order):
        sel=lab==ci
        if frac[ci]<.01:continue
        axe.scatter(X[sel,1],X[sel,0],s=7,color=cols[min(r,3)])
        axe.text(X[sel,1].mean(),X[sel,0].max()+8,f'块 {r+1}：{100*frac[ci]:.0f}%',ha='center',fontsize=11,color=cols[min(r,3)],fontweight='bold')
    valid=int(np.sum(frac>=.15))
    axe.set_title(f'E  并查集（未断连接的连通分量）：{valid} 块各 ≥15% → 已分离',fontsize=12.5,loc='left',color=INK,pad=14)
    axe.set_xlim(X[:,1].min()-5,X[:,1].max()+5);axe.set_ylim(X[:,0].min()-5,X[:,0].max()+16)
    fig.text(.985,.012,'数据：P1_normal 回放（SM，真实动态仿真）data_v3/w3_figs/e3_P1_normal/state.npz；"合成值"：各向异性比例为模型假设',ha='right',fontsize=9.5,color=MUTED)
    print('overlaps:',check_text_overlap(fig))
    print([str(p) for p in save(fig,'E2_material_links')])

if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'));main()
