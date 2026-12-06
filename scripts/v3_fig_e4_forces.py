"""E4: knife force and hold (pad) force vs time with skill phases as background bands.

Data: evidence/v3/preview/SM_P1_normal and SM_P2_slip (timeseries.csv = sim.rows at
100 Hz; skill intervals from result.json 'skills'; verify outcomes from the
skill detail text). Real dynamic simulation, MuJoCo, development seeds 40100/40101.

  .venv/bin/python scripts/v3_fig_e4_forces.py   -> figs/v3/E4_force_curves.{png,svg,pdf}
"""
import csv,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
from v3_fig_common import setup_font,save,check_text_overlap,PHASE_COLORS,PHASE_CN,INK,MUTED,ROOT

RUNS=[('SM_P1_normal','P1 正常场景（开发种子 40100）'),('SM_P2_slip','P2 侧向推动 2.5 N / 0.2 s（开发种子 40101）')]
KNIFE='#c0392b';HOLD='#2563a8'

def load(name):
    d=ROOT/'evidence/v3/preview'/name;r=json.loads((d/'result.json').read_text())
    rows=list(csv.DictReader((d/'timeseries.csv').open()))
    ts={k:np.array([float(x[k]) for x in rows]) for k in ('t','force_norm','force_z','hold_force_z','broken_fraction')}
    return r,ts

def verify_word(e):
    if e['skill']!='verify':return None
    return '已分离' if 'separated' in e['detail'] and 'NOT' not in e['detail'] else '未分离'

def main():
    setup_font()
    fig,axes=plt.subplots(2,1,figsize=(16,9.6),gridspec_kw={'height_ratios':[1,1.25],'hspace':.42})
    fig.subplots_adjust(left=.06,right=.985,top=.86,bottom=.1)
    fig.suptitle('切割力曲线：刀力与压持力随时间变化（固定状态机 SM，真实动态仿真，MuJoCo）',fontsize=18,fontweight='bold',color=INK,y=.975)
    fig.text(.5,.928,'背景色块 = 当前执行的技能；刀力 = 右腕力传感器合力（扣偏置）；压持力 = 左腕法向力 z；100 Hz 记录',ha='center',fontsize=12,color=MUTED)
    used=set()
    for ax,(name,title) in zip(axes,RUNS):
        r,ts=load(name);T=ts['t'][-1]
        for e in r['skills']:
            a,b=e['sim_time_start'],e['sim_time']
            if b-a<.05:continue
            ax.axvspan(a,b,color=PHASE_COLORS.get(e['skill'],'#eee'),lw=0,zorder=0);used.add(e['skill'])
            lab=PHASE_CN.get(e['skill'],e['skill']);vw=verify_word(e)
            if b-a>=1.6:
                ax.text((a+b)/2,1.015,lab,transform=ax.get_xaxis_transform(),ha='center',va='bottom',fontsize=10.5,color=INK)
            if vw:ax.text((a+b)/2,.92,vw,transform=ax.get_xaxis_transform(),ha='center',fontsize=10.5,
                          color='#1f7a3a' if vw=='已分离' else '#a33',fontweight='bold',
                          bbox=dict(boxstyle='round,pad=.2',fc='white',ec='none',alpha=.85))
        ax.plot(ts['t'],ts['force_norm'],color=KNIFE,lw=1.2,label='刀力（右腕合力）',zorder=3)
        ax.plot(ts['t'],ts['hold_force_z'],color=HOLD,lw=1.2,label='压持力（左腕 z）',zorder=3)
        pk=int(np.argmax(ts['force_norm']))
        ax.annotate(f'峰值刀力 {ts["force_norm"][pk]:.2f} N',(ts['t'][pk],ts['force_norm'][pk]),xytext=(12,10),textcoords='offset points',
                    fontsize=10.5,color=KNIFE,arrowprops=dict(arrowstyle='-',color=KNIFE,lw=.8))
        ps=r['overrides'].get('dist_push_start')
        if ps:
            ax.axvline(ps,color='#7a3fb0',lw=1.6,ls='--',zorder=4)
            ax.text(ps+.4,.62,f'外力推动\n{r["overrides"]["dist_push_force"]:g} N × {r["overrides"]["dist_push_duration"]:g} s',
                    transform=ax.get_xaxis_transform(),fontsize=10.5,color='#7a3fb0',va='center',
                    bbox=dict(boxstyle='round,pad=.2',fc='white',ec='none',alpha=.85))
        ok='成功' if r['success'] else '失败';cuts=sum(e['skill']=='cut' for e in r['skills'])
        ax.set_title(f'{title} — {ok}，{cuts} 次下刀，用时 {r["sim_seconds"]:.1f} s，'
                     f'切线误差 {1000*r["eval"]["cuts"][0]["error_m"]:.1f} mm，两块 {"/".join(f"{100*x:.0f}%" for x in r["eval"]["mass_fractions"])}',
                     fontsize=13,color=INK,loc='left',pad=24)
        ax.set_xlim(0,T);ax.set_ylim(-.3,max(4.2,ts['force_norm'].max()*1.15,ts['hold_force_z'].max()*1.3))
        ax.set_ylabel('力 (N)',fontsize=12);ax.grid(axis='y',color='#e6e6e6',lw=.8,zorder=1)
        ax.tick_params(labelsize=10.5)
    axes[-1].set_xlabel('仿真时间 (s)',fontsize=12)
    handles=[Line2D([],[],color=KNIFE,lw=2,label='刀力（右腕合力）'),Line2D([],[],color=HOLD,lw=2,label='压持力（左腕 z）')]
    order=['observe','stabilize','align','cut','retract','verify','release','recover']
    handles+=[Patch(color=PHASE_COLORS[s],label=f'{PHASE_CN[s]} {s}') for s in order if s in used]
    fig.legend(handles=handles,loc='lower center',ncol=len(handles),fontsize=10.5,frameon=False,bbox_to_anchor=(.5,.005))
    fig.text(.985,.905,'数据：evidence/v3/preview/SM_P1_normal、SM_P2_slip',ha='right',fontsize=9.5,color=MUTED)
    print('overlaps:',check_text_overlap(fig))
    print([str(p) for p in save(fig,'E4_force_curves')])

if __name__=='__main__':main()
