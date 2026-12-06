"""E3: before / during / after the cut, same fixed view, frames of one real dynamic
episode (replay of preview SM P1_normal, written by scripts/v3_fig_e3_render.py).

  .venv/bin/python scripts/v3_fig_e3_compose.py  -> figs/v3/E3_before_during_after.{png,svg,pdf}
"""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import numpy as np
import matplotlib.pyplot as plt
from PIL import Image
import v3_fig_common as FC
from v3_fig_common import setup_font,save,check_text_overlap,INK,MUTED,L

SRC=Path.home()/'Documents/chicken_cutting/data_v3/w3_figs/e3_P1_normal'
VIEW='close_az290';CROP=(200,150,1100,960)       # x0,y0,x1,y1 in the 1280x960 frame

def frame_at(t,tt):return int(np.argmin(np.abs(t-tt)))

def main():
    FC.set_lang();setup_font();info=json.loads((SRC/'done.json').read_text());z=np.load(SRC/'state.npz');t=z['t'];nb=z['broken']
    ev={e['skill']:e for e in info['events']};cut=ev['cut']
    total=int(nb[-1]);half=int(np.argmax(nb>=total/2))
    picks=[(L('切前','Before'),frame_at(t,cut['t_start']),L('对刀完成、下刀之前','knife aligned, before the stroke')),
           (L('切中','During'),half,L('约一半连接已断','about half of the links broken')),
           (L('切后','After'),len(t)-1,L('验证"已分离"并释放后','verified "separated", pad released'))]
    fig=plt.figure(figsize=(18,8.4));fig.patch.set_facecolor('white')
    fig.suptitle(L('断裂前后对比（同一固定视角，同一真实动态仿真回合的帧）','Before / during / after the cut (same fixed view, frames of one real dynamic simulation episode)'),fontsize=19,fontweight='bold',color=INK,y=.97)
    mf=" / ".join(f"{100*x:.0f}%" for x in info["eval"]["mass_fractions"]);err=1000*info["eval"]["cuts"][0]["error_m"]
    fig.text(.5,.905,L(f'固定状态机 SM 回放预览场景 P1_normal（开发种子 40100，MuJoCo）；回放结果与预览完全一致：{total} 根连接断开，两块 {mf}，切线误差 {err:.1f} mm',
                       f'State machine SM, replay of preview scene P1_normal (dev seed 40100, MuJoCo), identical to the preview run: {total} links broken, pieces {mf}, cut-line error {err:.1f} mm'),
             ha='center',fontsize=12,color=MUTED)
    W=.31;gap=(1-3*W)/4
    for k,(lab,i,desc) in enumerate(picks):
        ax=fig.add_axes([gap+k*(W+gap),.2,W,.62]);im=np.asarray(Image.open(SRC/VIEW/f'{i:04d}.jpg'))
        x0,y0,x1,y1=CROP;ax.imshow(im[y0:y1,x0:x1]);ax.set_xticks([]);ax.set_yticks([])
        for s in ax.spines.values():s.set_color('#c9d2dc');s.set_linewidth(1.2);s.set_visible(True)
        ax.set_title(f'{lab}  t = {t[i]:.1f} s',fontsize=16,fontweight='bold',color=INK,pad=8)
        ax.text(.5,-.045,f'{desc}'+L('；已断连接 ','; broken links ')+f'{nb[i]} / {total}',transform=ax.transAxes,ha='center',va='top',fontsize=12.5,color=INK)
    # strip: broken links vs time with the three picks
    ax=fig.add_axes([.08,.06,.86,.075]);ax.plot(t,nb,color='#d62728',lw=2)
    ax.axvspan(cut['t_start'],cut['t_end'],color='#f7d2d0',lw=0,zorder=0)
    for lab,i,_ in picks:
        ax.axvline(t[i],color=INK,lw=1,ls='--');ax.text(t[i],nb.max()*1.08,lab,ha='center',va='bottom',fontsize=11,color=INK)
    ax.set_xlim(0,t[-1]);ax.set_ylim(0,nb.max()*1.05);ax.set_yticks([0,total]);ax.tick_params(labelsize=10)
    ax.set_xlabel(L('仿真时间 (s)（粉色 = 切割技能）','simulated time (s) (pink = cut skill)'),fontsize=11);ax.set_ylabel(L('断链','broken'),fontsize=10.5)
    for s in ('top','right'):ax.spines[s].set_visible(False)
    print('overlaps:',check_text_overlap(fig))
    print([str(p) for p in save(fig,'E3_before_during_after')])

if __name__=='__main__':main()
