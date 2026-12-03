"""Stage 3: material block alone in Isaac (126 PhysX rigid particles, same
dualcut.tissue.Tissue forces).  Rest 5 s; internal force/moment balance;
zero relative motion -> zero damage (virtual stationary knife in the seam
with cutting enabled); run once per --dt, compare with stage3_compare.py.
Output: isaac/results/stage3_dt<dt>.json"""
import argparse
from _common import start_app, write_result, provenance, log
ap = argparse.ArgumentParser(); ap.add_argument('--dt', type=float, default=.001); ap.add_argument('--seconds', type=float, default=5.)
args, _ = ap.parse_known_args()
app = start_app()
import time
import numpy as np
from dualcut.config import Config
from dualcut.isaac.backend import IsaacCuttingSim

cfg = Config(dt=args.dt)
res = {'stage': 3, 'dt': args.dt, 'provenance': provenance(cfg), 'checks': {}}
try:
    sim = IsaacCuttingSim(cfg, arms=(), with_tissue=True, cameras=(), init_poses=False)
    T = sim.tissue
    p0, _ = sim.nodes(); res['initial_centroid'] = p0.mean(0)
    # virtual stationary knife at the seam centre, half-depth, cutting enabled
    knife_p = T.center + np.array([0, 0, cfg.node_radius + cfg.height / 2]); knife_R = np.eye(3)
    max_f_sum = 0.; max_m_sum = 0.; max_cut_balance = 0.; samples = []
    n = round(args.seconds / cfg.dt); t0 = time.perf_counter()
    orig_cut = T.cutting_forces
    def cut_with_virtual_knife(p, v, kp, kv, kR, dt, enabled, kw):
        nodef, kf = orig_cut(p, v, knife_p, np.zeros(3), knife_R, dt, True, np.zeros(3))
        return nodef, kf
    for k in range(n):
        p, v = sim.nodes()
        f = T.elastic_forces(p, v)
        c = p.mean(0)
        max_f_sum = max(max_f_sum, float(np.linalg.norm(f.sum(0))))
        max_m_sum = max(max_m_sum, float(np.linalg.norm(np.cross(p - c, f).sum(0))))
        nf, kf = cut_with_virtual_knife(p, v, None, None, None, cfg.dt, True, None)
        max_cut_balance = max(max_cut_balance, float(np.linalg.norm(nf.sum(0) + kf)))
        # apply the elastic forces + virtual-knife node forces through the backend path
        F = np.zeros((T.n, 3), np.float32); F[sim._node_perm] = f + nf
        sim.nodes_view.apply_forces_and_torques_at_position(F, None, None, sim._node_idx, True)
        sim.world.step(render=False); sim.data.time += cfg.dt; sim._refresh()
        if not np.all(np.isfinite(sim._np)) or np.max(np.abs(sim._nv)) > 10: raise RuntimeError('TISSUE_UNSTABLE')
        if k % round(.05 / cfg.dt) == 0:
            pp, vv = sim.nodes(); samples.append([sim.data.time, *pp.mean(0), float(np.abs(vv).max()), float(pp[:, 2].max())])
    wall = time.perf_counter() - t0
    p, v = sim.nodes(); samples = np.array(samples)
    res['wall_s'] = wall; res['steps_per_wall_s'] = n / wall
    res['final_centroid'] = p.mean(0); res['final_top_z'] = float(p[:, 2].max()); res['final_bottom_z'] = float(p[:, 2].min())
    res['final_max_node_speed'] = float(np.abs(v).max())
    t1 = samples[:, 0] >= 1.0
    res['centroid_drift_1s_to_end_m'] = float(np.linalg.norm(samples[t1, 1:4][-1] - samples[t1, 1:4][0]))
    res['centroid_xy_drift_total_m'] = float(np.linalg.norm(p.mean(0)[:2] - p0.mean(0)[:2]))
    res['sag_top_z_m'] = float(p0[:, 2].max() - p[:, 2].max())
    res['max_elastic_force_sum_N'] = max_f_sum; res['max_elastic_moment_sum_Nm'] = max_m_sum
    res['max_cut_action_reaction_residual_N'] = max_cut_balance
    res['damage_max'] = float(T.damage.max()); res['fracture_energy_max_J'] = float(T.energy.max())
    res['node_positions_final'] = p; res['timeseries_t_cx_cy_cz_vmax_topz'] = samples
    res['checks']['no_drift_after_settle_lt_0.5mm'] = res['centroid_drift_1s_to_end_m'] < 5e-4
    res['checks']['no_lateral_slide_lt_1mm'] = res['centroid_xy_drift_total_m'] < 1e-3
    res['checks']['at_rest_max_speed_lt_5mm_s'] = res['final_max_node_speed'] < 5e-3
    res['checks']['internal_force_balance'] = max_f_sum < 1e-9 and max_m_sum < 1e-9
    res['checks']['cut_action_reaction'] = max_cut_balance < 1e-12
    res['checks']['zero_motion_zero_damage'] = res['damage_max'] == 0.0
    res['checks']['no_fracture'] = T.broken_fraction == 0.0
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
write_result(f'stage3_dt{args.dt:g}', res)
app.close()
