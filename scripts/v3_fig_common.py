"""Shared helpers for the v3 report figures (E1-E8): CJK font, palette, boxes, arrows, save."""
import os
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch

ROOT=Path(__file__).resolve().parents[1]
FIGS=Path.home()/'Documents/chicken_cutting/figs/v3'
VIDEOS=Path.home()/'Documents/chicken_cutting/videos/v3'

LANG='zh'
def set_lang(argv=None):
    """'--lang en' on the command line -> English labels, output to figs/v3/en/."""
    import sys
    global LANG
    a=sys.argv if argv is None else argv
    LANG='en' if ('--lang' in a and a[a.index('--lang')+1]=='en') or '--en' in a else 'zh'
    return LANG
def L(zh,en):return en if LANG=='en' else zh
PHASE_EN={'observe':'observe','stabilize':'stabilize','align':'align','cut':'cut','retract':'retract','verify':'verify',
          'release':'release','recover':'recover','abort':'abort'}
def phase_label(s):return PHASE_EN.get(s,s) if LANG=='en' else PHASE_CN.get(s,s)

def setup_font():
    """Noto Sans CJK SC for every text (Chinese labels), embedded as paths in SVG/PDF."""
    for f in ('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
              '/usr/share/fonts/opentype/noto/NotoSansCJK-Medium.ttc'):
        if os.path.exists(f):font_manager.fontManager.addfont(f)
    plt.rcParams.update({'font.family':'Noto Sans CJK SC','axes.unicode_minus':False,'svg.fonttype':'path',
                         'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})

# palette (method colours fixed across all figures)
INK='#1d2733';MUTED='#5b6878';GRID='#e3e8ee'
C={'AG':'#2f6fd0','SM':'#e07a1f','DPstate':'#2a9d74','DPimage':'#8a5cc2','oracle':'#444444'}
NAME={'AG':'Agentic（GPT）','SM':'固定状态机 SM','DPstate':'DP-state','DPimage':'DP-image'}
NAME_EN={'AG':'Agentic (GPT)','SM':'State machine (SM)','DPstate':'DP-state','DPimage':'DP-image'}
METHODS=('AG','SM','DPstate','DPimage')
def mname(m):return NAME_EN.get(m,m) if LANG=='en' else NAME.get(m,m)
KIND={'normal':('标准场景','nominal'),'slip_push_weak':('弱推动','weak push'),'slip_push_strong':('强推动（滑移）','strong push (slip)'),
      'lens_occlusion':('相机遮挡','camera occlusion'),'lateral_offset':('横向偏移 25–35 mm','lateral offset 25–35 mm'),
      'shape_ood':('新形状（分布外）','unseen shape (OOD)'),'stiffness_ood':('低刚度（分布外）','low stiffness (OOD)'),
      'push_occlusion_sync':('推动 + 遮挡同时','push + occlusion together'),'bump_after_cut':('切后碰撞','bump after the cut'),
      'I1_three_pieces':('I1 切成三段','I1 three pieces'),'I2_cut_at_third':('I2 在 1/3 处切','I2 cut at one third'),
      'I3_trim_tip_then_halve':('I3 先修尖再对半','I3 trim tip, then halve')}
def kname(k):return KIND[k][1 if LANG=='en' else 0] if k in KIND else k
PHASE_COLORS={'observe':'#dfe7f3','stabilize':'#d9efe4','align':'#fbe8c8','cut':'#f7d2d0','retract':'#e6dff3',
              'verify':'#d6ecf3','release':'#ececec','recover':'#f9d9ec','abort':'#f3c4c4','move':'#f4f4f4'}
PHASE_CN={'observe':'观测','stabilize':'压持','align':'对刀','cut':'切割','retract':'抬刀','verify':'验证',
          'release':'释放','recover':'恢复','abort':'中止'}

def box(ax,x,y,w,h,fc='#f6f8fc',ec='#c6d0dc',lw=1.4,r=10,z=3,ls='-'):
    p=FancyBboxPatch((x,y),w,h,boxstyle=f'round,pad=0,rounding_size={r}',facecolor=fc,edgecolor=ec,linewidth=lw,zorder=z,linestyle=ls)
    ax.add_patch(p);return p

def text(ax,x,y,s,size=12,color=INK,weight='normal',ha='center',va='center',z=6,**kw):
    return ax.text(x,y,s,fontsize=size,color=color,fontweight=weight,ha=ha,va=va,zorder=z,linespacing=1.4,**kw)

def arrow(ax,p0,p1,color=MUTED,lw=1.6,style='-|>',ms=14,ls='-',rad=0.,z=2):
    a=FancyArrowPatch(p0,p1,arrowstyle=style,mutation_scale=ms,lw=lw,color=color,linestyle=ls,zorder=z,
                      connectionstyle=f'arc3,rad={rad}',shrinkA=0,shrinkB=0)
    ax.add_patch(a);return a

def save(fig,name,dpi=220):
    d=FIGS/'en' if LANG=='en' else FIGS
    d.mkdir(parents=True,exist_ok=True);out=[]
    for ext in ('png','svg','pdf'):
        p=d/f'{name}.{ext}';fig.savefig(p,dpi=dpi if ext=='png' else None,facecolor=fig.get_facecolor());out.append(p)
    plt.close(fig);return out

def check_text_overlap(fig,pad=1.0):
    """List pairs of visible text artists whose rendered boxes overlap (self-check)."""
    fig.canvas.draw();r=fig.canvas.get_renderer()
    ts=[t for t in fig.findobj(matplotlib.text.Text) if t.get_visible() and t.get_text().strip()]
    bb=[(t,t.get_window_extent(r).expanded(1,1)) for t in ts];bad=[]
    for i in range(len(bb)):
        for j in range(i+1,len(bb)):
            a,b=bb[i][1],bb[j][1]
            if a.x0<b.x1-pad and b.x0<a.x1-pad and a.y0<b.y1-pad and b.y0<a.y1-pad:bad.append((bb[i][0].get_text()[:30],bb[j][0].get_text()[:30]))
    return bad

def route(ax,pts,color=MUTED,lw=1.6,ls='-',ms=14,z=2,head=True):
    """Orthogonal polyline with an arrow head on the last segment."""
    xs=[p[0] for p in pts];ys=[p[1] for p in pts]
    if len(pts)>2:ax.plot(xs[:-1],ys[:-1],color=color,lw=lw,ls=ls,zorder=z,solid_capstyle='butt')
    arrow(ax,pts[-2],pts[-1],color,lw,'-|>' if head else '-',ms,ls,0.,z)
