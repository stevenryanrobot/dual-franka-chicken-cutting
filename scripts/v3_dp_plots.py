"""English figures for the DP full phase (Chinese versions kept where they exist).

  .venv/bin/python scripts/v3_dp_plots.py
- evidence/v3/dp/DP<m>_<V>/train_curve_en.png  (from train_log.csv + summary.json)
- evidence/v3/dp/train_curves_en.png            (all variants, validation denoising loss)
- evidence/v3/dp/val_rollouts_en.png            (validation-rollout successes per variant x candidate)
"""
import csv,json,os
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];EV=ROOT/'evidence/v3/dp'
import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
plt.rcParams['font.sans-serif']=['Noto Sans CJK SC','DejaVu Sans'];plt.rcParams['axes.unicode_minus']=False
RUNS=['DPstate_V0','DPstate_V1','DPstate_V2','DPimage_V0','DPimage_V1','DPimage_V2']
NAME=lambda r:r.replace('DPstate','DP-state').replace('DPimage','DP-image').replace('_',' ')

def log(run):
    p=EV/run/'train_log.csv'
    return list(csv.DictReader(open(p))) if p.exists() else []

def one(run):
    L=log(run);sp=EV/run/'summary.json';S=json.loads(sp.read_text()) if sp.exists() else None
    if not L:return
    it=[int(r['iter']) for r in L];fig,ax=plt.subplots(1,2,figsize=(11,3.8))
    ax[0].semilogy(it,[float(r['train_loss']) for r in L],label='train (running mean)')
    ax[0].semilogy(it,[float(r['val_denoise_loss']) for r in L],label='validation (EMA, fixed t/noise)')
    if S:
        for c,ls in zip(S['candidates'],('--',':','-.')):ax[0].axvline(c['iter'],color='k',ls=ls,lw=.8,label=f"candidate {c['name']} @ {c['iter']}")
    ax[0].set_xlabel('iteration');ax[0].set_ylabel('denoising MSE');ax[0].legend(fontsize=8)
    ax[0].set_title(f"{NAME(run)}: diffusion loss"+(f" (stop: {S['stop']})" if S else ' (running)'))
    ax[1].semilogy(it,[float(r['val_action_mse_norm']) for r in L]);ax[1].set_xlabel('iteration');ax[1].set_ylabel('MSE (normalised)')
    ax[1].set_title('validation: DDIM-sampled action MSE (executed steps)')
    fig.tight_layout();fig.savefig(EV/run/'train_curve_en.png',dpi=120);plt.close(fig)

def all_curves():
    fig,ax=plt.subplots(1,2,figsize=(11,3.8))
    for k,m in enumerate(('DPstate','DPimage')):
        for v,c in zip(('V0','V1','V2'),('tab:blue','tab:orange','tab:green')):
            L=log(f'{m}_{v}')
            if L:ax[k].semilogy([int(r['iter']) for r in L],[float(r['val_denoise_loss']) for r in L],color=c,label=v)
        ax[k].set_title(f"{'DP-state' if m=='DPstate' else 'DP-image'}: validation denoising loss");ax[k].set_xlabel('iteration');ax[k].legend()
    ax[0].set_ylabel('denoising MSE (EMA weights)')
    fig.tight_layout();fig.savefig(EV/'train_curves_en.png',dpi=120);plt.close(fig)

def val_fig():
    rows=[]
    for run in RUNS:
        p=EV/'val_rollouts'/f'{run}.json'
        if not p.exists():continue
        for c in json.loads(p.read_text())['candidates']:
            if c['n_trials']:rows.append((f"{NAME(run)}\n{c['name']} @{c['iter']//1000}k",c['successes'],c['n_trials']))
    if not rows:return
    fig,ax=plt.subplots(figsize=(max(6,1.1*len(rows)),3.8));x=np.arange(len(rows))
    ax.bar(x,[r[1] for r in rows],color='tab:blue')
    for i,r in enumerate(rows):ax.text(i,r[1]+.2,f'{r[1]}/{r[2]}',ha='center',fontsize=9)
    ax.set_xticks(x);ax.set_xticklabels([r[0] for r in rows],fontsize=8);ax.set_ylabel('successes (20 validation scenes)')
    ax.set_ylim(0,20.5);ax.set_title('DP validation rollouts (seeds 30500-30519, unified evaluator)')
    fig.tight_layout();fig.savefig(EV/'val_rollouts_en.png',dpi=120);plt.close(fig)

if __name__=='__main__':
    for r in RUNS:one(r)
    all_curves();val_fig()
