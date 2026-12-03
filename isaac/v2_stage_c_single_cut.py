"""v2 stage c: single knife, real dynamic cut of the chicken breast in Isaac.

The right Panda (knife_6) is driven only through joint position targets by
the project's own dualcut.skills.SkillExecutor skills (observe -> align ->
move -> cut -> retract; force-admittance feed + sawing, IK servo on the
planning model).  The press plate stays parked (single-knife stage).  Cut
line from the 'oracle' observation (node positions), as in MuJoCo oracle mode.

Damage audit (every physics step): fracture-energy increment == fracture
work logged by FilletTissue.cutting_forces; no increment with cut disabled
or with the knife not moving; knife held still in the process zone for 2 s
with cutting enabled -> zero fracture work.
Output: isaac/results/v2_c_single_cut_dt<dt>.json (+ csv)"""
import argparse, csv, time
from _common import start_app, write_result, provenance, log, RESULTS
ap = argparse.ArgumentParser(); ap.add_argument('--dt', type=float, default=.001)
ap.add_argument('--velocity-source', default='displacement', choices=['displacement', 'physx'])
ap.add_argument('--engine', default='isaac', choices=['isaac', 'mujoco'])
args, _ = ap.parse_known_args()
TAG = f'v2_c_single_cut_dt{args.dt:g}' + ('_physxvel' if args.velocity_source == 'physx' else '') + ('_mujoco' if args.engine == 'mujoco' else '')
app = start_app() if args.engine == 'isaac' else None
import numpy as np
from v2_common import v2_config, DamageAudit, episode_metrics
from dualcut.skills import SkillExecutor, seam_frame, rot_z
cfg = v2_config(dt=args.dt)
res = {'stage': 'v2_c_single_cut', 'dt': cfg.dt, 'velocity_source': args.velocity_source, 'provenance': provenance(cfg), 'checks': {}, 'events': []}
t0 = time.perf_counter(); sim = None
try:
    if args.engine == 'isaac':
        from dualcut.isaac.backend_v2 import IsaacV2Sim
        sim = IsaacV2Sim(cfg, cameras=(), velocity_source=args.velocity_source)
    else:
        from dualcut.simulation import Simulation
        sim = Simulation(cfg)
    res['engine'] = args.engine
    audit = DamageAudit(sim)
    if hasattr(sim, 'step_hooks'):
        sim.step_hooks.append(audit)
    else:                                   # MuJoCo Simulation: wrap step() (instance only)
        _step = sim.step
        def _hooked(*a, **k):
            _step(*a, **k); audit(sim)
        sim.step = _hooked
    ex = SkillExecutor(sim, 'oracle', 'force')
    r = ex.execute('observe'); res['events'].append(r.dump())
    res['events'].append(('align', ex.do_align()))
    o = ex.observation; _, _, yaw = seam_frame(o)
    # ---- knife held still with its edge 0.5 mm above the highest node under
    # the blade (test set-up uses node positions); the process-zone ramp
    # (fl_band = 4 mm ahead of the edge) then covers the top ~3.5 mm of
    # material: links there are in the zone, cutting ON, no commanded motion.
    pn, _ = sim.nodes(); kp_, kR_ = sim.right.pose(); loc = (pn - kp_) @ kR_; bl = sim.tissue.blade
    under = (np.abs(loc[:, 1]) < .004) & (loc[:, 0] > bl['x_min']) & (loc[:, 0] < bl['work'][1])
    top = float(pn[under, 2].max()); res['hold_edge_above_local_top_m'] = .0005
    ex.move(sim.right, [o.center[0], o.center[1], top + .0005], duration=1.5, rotation=rot_z(yaw))
    pn, _ = sim.nodes(); kp_, kR_ = sim.right.pose(); loc = (pn - kp_) @ kR_
    T_ = sim.tissue; a_, b_ = T_.edges.T; cr = (loc[a_, 1] >= 0) != (loc[b_, 1] >= 0)
    tt = np.where(cr, loc[a_, 1] / np.where(cr, loc[a_, 1] - loc[b_, 1], 1.), 0.); cz = loc[a_, 2] + tt * (loc[b_, 2] - loc[a_, 2])
    cx = loc[a_, 0] + tt * (loc[b_, 0] - loc[a_, 0])
    res['hold_links_in_process_zone'] = int(np.sum(cr & (cx >= bl['x_min']) & (cx <= bl['x_max']) & (T_.edge_z(cx) - cz < sim.cfg.fl_band)))
    sim.cut_enabled = True; e0 = float(sim.tissue.energy.sum()); k0 = len(audit.rows); tr = []
    for _ in range(round(2. / ex.dt)):
        ex.tick('hold_in_zone')
        tr.append([float(sim.data.time), float(np.abs(sim.tissue.traction).max()), int(np.count_nonzero(sim.tissue.traction[:, 1])),
                   float(np.linalg.norm(sim.knife_velocity)), float(sim.contact_force(sim.right, False)[2]), float(sim.tissue.energy.sum() - e0), audit.rel, float(sim.right.pose()[0][2])])
    sim.cut_enabled = False
    res['hold_trace_cols'] = ['t', 'max_abs_traction', 'n_traction_z', 'knife_speed', 'wrist_fz', 'fracture_energy', 'rel_speed', 'knife_z']; res['hold_trace'] = tr
    H = np.array(audit.rows[k0:])
    res['hold_in_zone'] = {'fracture_energy_J': float(sim.tissue.energy.sum() - e0), 'max_knife_speed_m_s': float(H[:, 3].max()),
                           'active_links_with_traction_max': int(max(x[2] for x in tr)), 'max_abs_traction_N': float(max(x[1] for x in tr)),
                           'wrist_fz_end_N': tr[-1][4], 'damage_max': float(sim.tissue.damage.max())}
    # ---- cut (SkillExecutor.do_cut, unchanged) and retract
    tc0 = float(sim.data.time)
    res['events'].append(('cut', ex.do_cut())); res['cut_skill_duration_s'] = float(sim.data.time) - tc0
    res['events'].append(('retract', ex.do_retract()))
    T = sim.tissue
    res['broken_fraction'] = T.broken_fraction; res['separated'] = T.separated
    n, lab, frac = T.components(); res['components_mass_fraction'] = sorted(frac.tolist(), reverse=True)[:4]
    res['peak_wrist_force_norm_N'] = sim.peak_force; res['peak_abs_wrist_fz_N'] = sim.peak_abs_z
    res['max_lateral_error_m'] = sim.max_lateral_error
    res['metrics'] = episode_metrics(sim.rows, cfg)
    res['damage_audit'] = da = audit.summary(T.critical_energy)
    res['fracture_work_J'] = T.fracture_work; res['broken_links'] = int(np.count_nonzero(T.damage >= 1))
    res['wall_s'] = time.perf_counter() - t0
    res['checks']['zero_motion_zero_damage'] = res['hold_links_in_process_zone'] > 0 and res['hold_in_zone']['fracture_energy_J'] < 1e-6 * da['critical_energy_min_J']
    res['checks']['damage_only_from_fracture_work'] = da['energy_equals_logged_work_max_abs_err_J'] < 1e-12 and da['damage_steps_with_cut_disabled'] == 0
    res['checks']['damage_only_with_knife_material_relative_motion'] = da['damage_steps_with_rel_speed_lt_1e-4'] == 0
    res['checks']['full_separation'] = bool(T.separated)
    res['checks']['force_below_limit'] = sim.peak_force < cfg.max_force
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
    try:
        res['broken_fraction'] = sim.tissue.broken_fraction; res['peak_wrist_force_norm_N'] = sim.peak_force
    except Exception:
        pass
try:
    with (RESULTS / f'{TAG}.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(sim.rows[0])); w.writeheader(); w.writerows(sim.rows)
except Exception:
    pass
write_result(TAG, res)
if app: app.close()
