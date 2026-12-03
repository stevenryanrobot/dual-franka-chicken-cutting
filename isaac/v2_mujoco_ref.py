"""MuJoCo references for the Isaac v2 stages (run with ../.venv/bin/python).
  rest  [--dt]                    -> results/v2_mujoco_rest_dt<dt>.json
  episode --name N [--vision] [--set k=v ...] -> results/v2_mujoco/<N>/ (dualcut.run.episode) + metrics json
"""
import argparse, json, sys, csv
from pathlib import Path
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE.parent / 'src')); sys.path.insert(0, str(HERE))
import numpy as np
from v2_common import v2_config, rest_metrics, episode_metrics
from _common import _clean
ap = argparse.ArgumentParser(); ap.add_argument('mode', choices=['rest', 'episode'])
ap.add_argument('--dt', type=float, default=None); ap.add_argument('--name', default=None); ap.add_argument('--vision', default='oracle')
ap.add_argument('--config', default=None); ap.add_argument('--set', nargs='*', default=[])
a = ap.parse_args()
over = {}
from dualcut.config import Config
for kv in a.set:
    k, v = kv.split('='); over[k] = type(getattr(Config, k))(v)
cfg = v2_config(a.config, dt=a.dt, **over)
out = HERE / 'results'
if a.mode == 'rest':
    from dualcut.simulation import Simulation
    sim = Simulation(cfg)
    m = rest_metrics(sim)
    (out / f'v2_mujoco_rest_dt{cfg.dt:g}.json').write_text(json.dumps(_clean({'mujoco': m, 'config_sha256': cfg.digest()}), indent=2) + '\n')
    print({k: v for k, v in m.items() if k != 'trace'})
else:
    from dualcut.run import episode
    d = out / 'v2_mujoco' / a.name
    s = episode(cfg, d, a.vision, 'force')
    rows = list(csv.DictReader((d / 'timeseries.csv').open()))
    for r in rows:
        for k in r:
            if k != 'phase': r[k] = float(r[k])
    met = episode_metrics(rows, cfg)
    summ = json.loads((d / 'summary.json').read_text()) if (d / 'summary.json').exists() else s
    import hashlib
    shas = {f'sha256_{f}': hashlib.sha256((HERE.parent / 'src/dualcut' / f).read_bytes()).hexdigest()
            for f in ('skills.py', 'vision.py', 'control.py', 'fillet_tissue.py', 'agent.py', 'tools.py', 'meatrender.py', 'scene.py', 'config.py')}
    res = {'engine': 'mujoco', 'source_sha256': shas, 'name': a.name, 'vision': a.vision, 'config_sha256': cfg.digest(), 'overrides': over, 'dt': cfg.dt,
           'success': summ['success'], 'failure': summ.get('failure'), 'sim_seconds': summ['sim_seconds'],
           'peak_force_norm_N': summ['peak_force_norm_N'], 'peak_hold_force_norm_N': summ['peak_hold_force_norm_N'],
           'verify_log': summ.get('verify_log'), 'metrics': met, 'events': [(e['choice'], e['status'], round(e['sim_time'], 2), e['detail']) for e in summ['events']]}
    (out / f'v2_mujoco_{a.name}.json').write_text(json.dumps(_clean(res), indent=2) + '\n')
    print(json.dumps(_clean({k: res[k] for k in ('success', 'sim_seconds', 'peak_force_norm_N', 'peak_hold_force_norm_N', 'metrics')}), indent=1))
