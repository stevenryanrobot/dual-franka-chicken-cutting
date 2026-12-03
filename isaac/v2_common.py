"""Helpers shared by isaac/v2_stage*.py (Isaac) and v2_mujoco_ref.py (MuJoCo).
No Isaac imports here."""
import numpy as np

V2 = dict(tissue_model='fillet', knife_model='knife6')


def v2_config(path=None, **over):
    from dualcut.config import Config
    return Config.load(path, **{**V2, **{k: v for k, v in over.items() if v is not None}})


class DamageAudit:
    """Per-physics-step damage bookkeeping (step hook): fracture energy
    increment, logged fracture work, knife speed, and the knife-material
    relative speed (max |v_node - v_knife(at node)| over nodes within 1 cm of
    the blade plane and inside the blade extent) of the state the step's
    material forces were computed from, cut flag."""
    def __init__(self, sim):
        self.sim = sim; self.e = float(sim.tissue.energy.sum()); self.rows = []; self.rel = self._rel(sim)

    @staticmethod
    def _rel(sim):
        p, v = sim.nodes(); kp, kR = sim.right.pose()
        if hasattr(sim.right, 'tcp_velocity'):
            kv, kw = sim.right.tcp_velocity()
        else:                                    # MuJoCo Simulation: same call as Simulation.step
            import mujoco as mj
            vel = np.zeros(6); mj.mj_objectVelocity(sim.model, sim.data, mj.mjtObj.mjOBJ_SITE, sim.right.site, vel, 0)
            kv, kw = vel[3:], vel[:3]
        bl = sim.tissue.blade; loc = (p - kp) @ kR
        near = (np.abs(loc[:, 1]) < .01) & (loc[:, 0] >= bl['x_min']) & (loc[:, 0] <= bl['x_max']) & (loc[:, 2] <= bl['spine_z'])
        if not near.any():
            return 0.
        vk = kv + np.cross(kw, p[near] - kp)
        return float(np.linalg.norm(v[near] - vk, axis=1).max())

    def __call__(self, sim):
        e1 = float(sim.tissue.energy.sum())
        self.rows.append((float(sim.data.time), e1 - self.e, sim.tissue.last_power * sim.cfg.dt,
                          float(np.linalg.norm(sim.knife_velocity)), int(sim.cut_enabled), self.rel))
        self.e = e1; self.rel = self._rel(sim)

    def summary(self, crit, t_range=None):
        L = np.array(self.rows)
        if t_range is not None:
            L = L[(L[:, 0] > t_range[0]) & (L[:, 0] <= t_range[1])]
        dE, work, spd, en, rs = L[:, 1], L[:, 2], L[:, 3], L[:, 4], L[:, 5]
        dmg = dE > 0
        return {'physics_steps': len(L),
                'energy_equals_logged_work_max_abs_err_J': float(np.max(np.abs(dE - work))),
                'steps_with_damage_increase': int(dmg.sum()),
                'damage_steps_with_cut_disabled': int(np.sum(dmg & (en == 0))),
                'damage_steps_with_rel_speed_lt_1e-4': int(np.sum(dmg & (rs < 1e-4))),
                'min_rel_speed_on_damage_steps_m_s': float(rs[dmg].min()) if dmg.any() else None,
                'damage_steps_with_knife_speed_lt_1e-4_info': int(np.sum(dmg & (spd < 1e-4))),
                'total_fracture_energy_J': float(dE.sum()), 'critical_energy_min_J': float(np.min(crit))}


def episode_metrics(rows, cfg):
    """Metrics compared between engines (same definitions for both CSVs)."""
    t = np.array([r['t'] for r in rows]); ph = np.array([r['phase'] for r in rows])
    bf = np.array([float(r['broken_fraction']) for r in rows])
    cut = ph == 'cut'
    out = {}
    t_cut0 = float(t[cut][0]) if cut.any() else None
    sep = np.flatnonzero(bf >= 1.0)
    out['t_cut_start_s'] = t_cut0
    out['t_separated_s'] = float(t[sep[0]]) if len(sep) else None
    out['separation_after_cut_start_s'] = (out['t_separated_s'] - t_cut0) if (len(sep) and t_cut0 is not None) else None
    out['cut_phase_duration_s'] = float(t[cut][-1] - t[cut][0]) if cut.any() else None
    fz = np.array([float(r['force_norm']) for r in rows]); hz = np.array([float(r['hold_force_z']) for r in rows])
    hn = np.array([float(r['hold_force_norm']) for r in rows])
    if cut.any():
        out['knife_force_norm_cut_max_N_100Hz'] = float(fz[cut].max())
        out['knife_force_norm_cut_mean_N'] = float(fz[cut].mean())
        out['knife_force_norm_cut_p95_N'] = float(np.percentile(fz[cut], 95))
        out['pad_force_z_cut_mean_N'] = float(hz[cut].mean()); out['pad_force_z_cut_std_N'] = float(hz[cut].std())
        out['pad_force_norm_cut_max_N'] = float(hn[cut].max())
        inmat = cut & (bf < 1.0)
        out['frac_cut_samples_lt_0.1N_before_separation'] = float(np.mean(fz[inmat] < .1)) if inmat.any() else None
    return out


def rel(a, b):
    return abs(a - b) / max(abs(b), 1e-9)


def rest_metrics(sim, seconds=5.0, sample=.05):
    """Tissue at rest (cut disabled, arms parked at their initial poses):
    sample node state for `seconds`; works on both backends."""
    T = sim.tissue; rest = T.rest
    p0, _ = sim.nodes(); t0 = float(sim.data.time)
    n = round(sample / sim.cfg.dt); trace = []
    for k in range(round(seconds / sample)):
        for _ in range(n):
            sim.step()
        p, v = sim.nodes()
        trace.append([float(sim.data.time) - t0, *(p.mean(0) - p0.mean(0)), float(np.abs(v).max()), float(T.damage.max())])
    p, v = sim.nodes()
    f = T.elastic_forces(p, np.zeros_like(p))
    c = p.mean(0)
    out = {'t_start_s': t0, 'seconds': seconds,
           'centroid_drift_xy_m': float(np.linalg.norm((p.mean(0) - p0.mean(0))[:2])),
           'centroid_drift_z_m': float((p.mean(0) - p0.mean(0))[2]),
           'centroid_drift_xy_last4s_m': float(np.linalg.norm(np.array(trace[-1][1:3]) - np.array(trace[len(trace) // 5][1:3]))),
           'sink_mean_z_vs_rest_m': float(p[:, 2].mean() - rest[:, 2].mean()),
           'sink_top_max_z_vs_rest_m': float(p[:, 2].max() - rest[:, 2].max()),
           'height_m': float(p[:, 2].max() - sim.cfg.table_z),
           'node_z_min_m': float(p[:, 2].min()),
           'max_node_disp_vs_rest_m': float(np.linalg.norm(p - rest, axis=1).max()),
           'max_node_disp_during_window_m': float(np.linalg.norm(p - p0, axis=1).max()),
           'final_max_speed_m_s': float(np.abs(v).max()),
           'damage_max': float(T.damage.max()), 'fracture_work_J': float(T.fracture_work),
           'broken_links': int(np.count_nonzero(T.damage >= 1)), 'separated': bool(T.separated),
           'internal_force_sum_N': float(np.linalg.norm(f.sum(0))),
           'internal_torque_sum_Nm': float(np.linalg.norm(np.cross(p - c, f).sum(0))),
           'elastic_energy_J': float(T.elastic_energy(p)),
           'trace_cols': ['t', 'dcx', 'dcy', 'dcz', 'max_abs_v', 'damage_max'], 'trace': trace}
    return out
