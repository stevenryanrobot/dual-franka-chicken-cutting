#!/usr/bin/env python3
"""Export a paper/presentation-ready plot from actual episode logs."""
import argparse,csv,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

p=argparse.ArgumentParser();p.add_argument('run');a=p.parse_args();root=Path(a.run)
rows=list(csv.DictReader((root/'timeseries.csv').open()))
data=lambda key:np.array([float(r[key]) for r in rows])
t=data('t');fig,axes=plt.subplots(3,1,figsize=(9,7),sharex=True,layout='constrained')
axes[0].plot(t,data('force_z'),label='Knife wrist Fz');axes[0].plot(t,data('hold_force_z'),label='Support wrist Fz')
axes[0].set_ylabel('World force (N)');axes[0].legend(loc='upper right')
axes[1].plot(t,1000*data('knife_z'),color='#267ca3',label='Knife edge')
axes[1].set_ylabel('World height (mm)');axes[1].legend()
axes[2].plot(t,data('broken_fraction'),label='Broken seam links');axes[2].plot(t,data('damage_mean'),label='Mean damage')
axes[2].set_ylabel('Fraction');axes[2].set_xlabel('Simulation time (s)');axes[2].set_ylim(-.03,1.05);axes[2].legend()
for ax in axes:ax.grid(alpha=.2)
summary=json.loads((root/'summary.json').read_text())
fig.suptitle(f"Dual Franka cutting | {summary['vision']} | {summary['controller']} | success={summary['success']}\nSynthetic tissue / predefined fracture seam")
fig.savefig(root/'metrics.png',dpi=180);fig.savefig(root/'metrics.pdf');print(root/'metrics.png')
