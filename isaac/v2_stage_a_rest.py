"""v2 stage a: chicken breast (FilletTissue, 334 PhysX particles) at rest
for 5 s on the board, arms parked at their initial poses, cut disabled.
Checks: no drift, no damage, internal force/torque balance; sink compared
with MuJoCo (results/v2_mujoco_rest_dt*.json from v2_mujoco_ref.py).
Output: isaac/results/v2_a_rest_dt<dt>.json"""
import argparse, json
from _common import start_app, write_result, provenance, log, RESULTS
ap = argparse.ArgumentParser(); ap.add_argument('--dt', type=float, default=.001); ap.add_argument('--seconds', type=float, default=5.)
args, _ = ap.parse_known_args()
app = start_app()
import numpy as np
from v2_common import v2_config, rest_metrics
from dualcut.isaac.backend_v2 import IsaacV2Sim
cfg = v2_config(dt=args.dt)
res = {'stage': 'v2_a_rest', 'dt': cfg.dt, 'provenance': provenance(cfg), 'checks': {}}
try:
    sim = IsaacV2Sim(cfg, cameras=())
    res['n_nodes'] = sim.tissue.n; res['node_mass_total_kg'] = float(sim.tissue.node_mass.sum())
    res['isaac'] = m = rest_metrics(sim, args.seconds)
    ref_path = RESULTS / f'v2_mujoco_rest_dt{cfg.dt:g}.json'
    if ref_path.exists():
        ref = json.loads(ref_path.read_text())['mujoco']; res['mujoco'] = {k: v for k, v in ref.items() if k not in ('trace',)}
        res['sink_mean_z_diff_isaac_minus_mujoco_m'] = m['sink_mean_z_vs_rest_m'] - ref['sink_mean_z_vs_rest_m']
        res['height_diff_isaac_minus_mujoco_m'] = m['height_m'] - ref['height_m']
        res['checks']['sink_within_1mm_of_mujoco'] = abs(res['sink_mean_z_diff_isaac_minus_mujoco_m']) < .001
    else:
        res['mujoco'] = 'NOT_RUN (run ../.venv/bin/python v2_mujoco_ref.py rest first)'
    res['checks']['no_damage'] = m['damage_max'] == 0 and m['fracture_work_J'] == 0 and not m['separated']
    res['checks']['no_xy_drift_lt_0.5mm'] = m['centroid_drift_xy_m'] < 5e-4
    res['checks']['settled_speed_lt_1mm_s'] = m['final_max_speed_m_s'] < 1e-3
    res['checks']['internal_force_balance'] = m['internal_force_sum_N'] < 1e-9 and m['internal_torque_sum_Nm'] < 1e-9
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
write_result(f'v2_a_rest_dt{args.dt:g}', res)
app.close()
