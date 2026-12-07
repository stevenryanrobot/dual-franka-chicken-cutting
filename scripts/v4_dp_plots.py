"""English figures for the v4 DP round (A6).
  .venv/bin/python scripts/v4_dp_plots.py
- evidence/v4/dp/<run>/train_curve_en.png for the v4 runs (V2c, V3, P2)
- evidence/v4/dp/train_curves_v4_en.png : validation denoising loss, v3 runs vs v4 runs
- evidence/v4/dp/val_rollouts_v4_en.png : validation successes of every candidate (v3 + v4) in the v4 selection
(P2 uses different min-max normalisers -> its denoising loss is on another scale; plotted but not comparable.)
"""
import csv,json,importlib.util
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];EV4=ROOT/'evidence/v4/dp';EV3=Path.home()/'Documents/chicken_cutting/dual_franka_cutting/evidence/v3/dp'
spec=importlib.util.spec_from_file_location('p3',ROOT/'scripts/v3_dp_plots.py');P3=importlib.util.module_from_spec(spec);spec.loader.exec_module(P3)
plt=P3.plt;NAME=P3.NAME
V4RUNS=['DPimage_V2c','DPstate_V3','DPimage_P2']
def log(ev,run):
    p=ev/run/'train_log.csv';return list(csv.DictReader(open(p))) if p.exists() else []
P3.EV=EV4
for r in V4RUNS:P3.one(r)
fig,ax=plt.subplots(1,2,figsize=(11,3.8))
for k,(m,runs) in enumerate((('DPstate',[(EV3,'DPstate_V0'),(EV3,'DPstate_V1'),(EV4,'DPstate_V3')]),('DPimage',[(EV3,'DPimage_V0'),(EV3,'DPimage_V2'),(EV4,'DPimage_V2c'),(EV4,'DPimage_P2')]))):
    for ev,run in runs:
        L=log(ev,run)
        if L:ax[k].semilogy([int(r['iter']) for r in L],[float(r['val_denoise_loss']) for r in L],label=('v4 ' if ev==EV4 else 'v3 ')+run.split('_')[1]+(' (other normaliser)' if run.endswith('P2') else ''),lw=1.6 if ev==EV4 else 1)
    ax[k].set_title(f"{NAME(m)}: validation denoising loss");ax[k].set_xlabel('iteration');ax[k].legend(fontsize=8)
ax[0].set_ylabel('denoising MSE (EMA weights)');fig.tight_layout();fig.savefig(EV4/'train_curves_v4_en.png',dpi=120);plt.close(fig)
rows=[]
for ev,run in [(EV3,'DPstate_V0'),(EV3,'DPstate_V1'),(EV4,'DPstate_V3'),(EV3,'DPimage_V0'),(EV3,'DPimage_V2'),(EV4,'DPimage_V2c'),(EV4,'DPimage_P2')]:
    p=ev/'val_rollouts'/f'{run}.json'
    if not p.exists():continue
    for c in json.loads(p.read_text())['candidates']:
        if c['n_trials'] and c['name'] in ('best','last'):rows.append((f"{'v4' if ev==EV4 else 'v3'} {NAME(run)}\n{c['name']} @{c['iter']//1000}k",c['successes'],c['n_trials'],ev==EV4))
fig,ax=plt.subplots(figsize=(max(6,1.05*len(rows)),3.9));x=np.arange(len(rows))
ax.bar(x,[r[1] for r in rows],color=['tab:orange' if r[3] else 'tab:blue' for r in rows])
for i,r in enumerate(rows):ax.text(i,r[1]+.2,f'{r[1]}/{r[2]}',ha='center',fontsize=8)
ax.set_xticks(x);ax.set_xticklabels([r[0] for r in rows],fontsize=7);ax.set_ylabel('successes (20 validation scenes)');ax.set_ylim(0,21)
ax.set_title('DP validation rollouts (seeds 30500-30519): v3 (blue) and v4 (orange) candidates');fig.tight_layout();fig.savefig(EV4/'val_rollouts_v4_en.png',dpi=120);plt.close(fig)
print('ok')
