"""Ablation G figure (English): ~/Documents/chicken_cutting/figs/v3/en/G_ablation.{png,pdf,svg}

  .venv/bin/python scripts/v3_ablation_fig.py [--root evidence/v3/formal/G]

Reads summary.json written by scripts/v3_ablation_summary.py. Panels per scene and group:
(a) success rate with Wilson 95% interval (n under each bar), (b) knife/hold overload ABORTs,
(c) mean knife force during knife-tissue contact (per-trial dots + mean). Peak force is not plotted
(its step-convergence check failed; see SUMMARY.md).
"""
import argparse,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
REPO=Path(__file__).resolve().parents[1]
OUT=Path.home()/'Documents/chicken_cutting/figs/v3/en'
SCENES=('G_nominal','G_resist_low','G_resist_high','G_offset')
SCENE_EN={'G_nominal':'Nominal','G_resist_low':'Low\nresistance','G_resist_high':'High\nresistance','G_offset':'Position\noffset'}
GROUPS=('A','B','C')
COL={'A':'#8a8f98','B':'#e07a1f','C':'#2f6fd0'}   # B = SM colour, C = AG colour (same as the other v3 figures)
NAME={'A':'A: rule + fixed feed','B':'B: rule + force admittance (SM)','C':'C: GPT + force admittance (AG)'}

def main():
    a=argparse.ArgumentParser();a.add_argument('--root',default=str(REPO/'evidence/v3/formal/G'));a.add_argument('--name',default='G_ablation')
    a=a.parse_args();S=json.loads((Path(a.root)/'summary.json').read_text())
    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'pdf.fonttype':42,'svg.fonttype':'path'})
    fig,ax=plt.subplots(1,3,figsize=(10.5,3.2),constrained_layout=True)
    x=np.arange(len(SCENES));w=.26
    for j,g in enumerate(GROUPS):
        xs=x+(j-1)*w;c=[S['cells'][f'{g}/{s}'] for s in SCENES]
        rate=[(k['successes']/k['n']) if k['n'] else np.nan for k in c]
        lo=[r-(k['wilson95'][0] if k['n'] else np.nan) for r,k in zip(rate,c)];hi=[(k['wilson95'][1] if k['n'] else np.nan)-r for r,k in zip(rate,c)]
        nC=sum(k['n'] for k in c);api=sum(k.get('api_errors',0) for k in c)
        lab=NAME[g]+(f' — stopped early: n={nC} valid, {api} API errors (GPT credit exhausted)' if api else '')
        ax[0].bar(xs,rate,w,color=COL[g],label=lab);ax[0].errorbar(xs,rate,yerr=[lo,hi],fmt='none',ecolor='#333',lw=.8,capsize=2)
        for xi,k in zip(xs,c):ax[0].text(xi,.02,f"{k['n']}",ha='center',va='bottom',fontsize=6.5,color='white' if k['n'] and k['successes'] else '#333')
        ax[1].bar(xs,[k['overload_aborts'] for k in c],w,color=COL[g])
        for xi,k in zip(xs,c):
            v=[t['mean_contact_N'] for t in k['trials'] if t['mean_contact_N'] is not None]
            if v:
                ax[2].scatter(np.full(len(v),xi)+np.linspace(-.06,.06,len(v)),v,s=7,color=COL[g],alpha=.6,lw=0)
                ax[2].plot([xi-.1,xi+.1],[np.mean(v)]*2,color='#222',lw=1.2)
    for k,(t,yl) in enumerate([('(a) Success rate (Wilson 95%; n in bar)','success rate'),('(b) Overload ABORTs','trials'),
                                ('(c) Mean knife force in contact','force norm (N)')]):
        ax[k].set_title(t,fontsize=9,loc='left');ax[k].set_ylabel(yl);ax[k].set_xticks(x,[SCENE_EN[s] for s in SCENES])
        ax[k].grid(axis='y',color='#e3e8ee',lw=.6);ax[k].set_axisbelow(True)
    ax[0].set_ylim(0,1.05);ax[2].set_ylim(bottom=0);ax[1].yaxis.get_major_locator().set_params(integer=True)
    ax[1].set_ylim(0,max(1,max(S['cells'][f'{g}/{s}']['overload_aborts'] for g in GROUPS for s in SCENES))*1.15)
    fig.legend(*ax[0].get_legend_handles_labels(),loc='outside lower center',ncol=2,frameon=False,fontsize=8)
    OUT.mkdir(parents=True,exist_ok=True)
    for ext in ('png','pdf','svg'):fig.savefig(OUT/f'{a.name}.{ext}',dpi=220 if ext=='png' else None)
    print(OUT/f'{a.name}.png')

if __name__=='__main__':main()
