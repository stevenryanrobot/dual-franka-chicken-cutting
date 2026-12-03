"""Stage 4: single knife, real dynamic cut in Isaac Sim.

The right Panda is driven only through joint position targets (min-jerk
joint interpolation + IK servo, same logic as dualcut.skills.move / do_cut).
Damage comes only from Tissue.cutting_forces fracture work, which needs
knife-material relative motion; nothing is triggered by time or target pose.
Seam centre comes from the 'oracle' observation (node mean), as in MuJoCo
oracle mode.  No hold pad in this stage (left arm absent).
Output: isaac/results/stage4_dt<dt>.json (+ csv)
"""
import argparse, csv, time
from _common import start_app, write_result, provenance, log, RESULTS
ap = argparse.ArgumentParser(); ap.add_argument('--dt', type=float, default=.001); ap.add_argument('--velocity-source', default='displacement', choices=['displacement', 'physx'])
args, _ = ap.parse_known_args()
TAG = 'physxvel' if args.velocity_source == 'physx' else 'dispvel'
app = start_app()
import numpy as np
from dualcut.config import Config
from dualcut.control import Admittance
from dualcut.simulation import SimulationError
from dualcut.isaac.backend import IsaacCuttingSim

cfg = Config(dt=args.dt)
res = {'stage': 4, 'dt': args.dt, 'velocity_source': args.velocity_source, 'provenance': provenance(cfg), 'checks': {}, 'events': []}
dtc = 1 / cfg.control_hz; sub = max(1, round(dtc / cfg.dt)); dtc = sub * cfg.dt
step_log = []


def tick(sim, phase):
    for _ in range(sub):
        e0 = sim.tissue.energy.sum(); sim.step(); e1 = sim.tissue.energy.sum()
        kv = sim.knife_velocity
        step_log.append((sim.data.time, e1 - e0, sim.tissue.last_power * cfg.dt, float(np.linalg.norm(kv)), int(sim.cut_enabled)))
        if np.linalg.norm(sim.contact_force(sim.right, False)) > cfg.max_force:
            raise SimulationError('KNIFE_OVERLOAD')
    if sim.forbidden_contacts():
        raise SimulationError(f'FORBIDDEN_CONTACT:{sim.forbidden_contacts()[0]}')
    sim.record(phase)


def move(sim, arm, target, duration=None):
    start, _ = arm.pose(); target = np.asarray(target, float)
    n = max(10, int(np.linalg.norm(target - start) / .008) + 1); qs = [sim.data.qpos[arm.qidx].copy()]
    for a in np.linspace(0, 1, n + 1)[1:]:
        q, ok = arm.solve(start + a * (target - start), seed=qs[-1], max_iter=120)
        if not ok: raise SimulationError('PLAN_FAILED: IK')
        bad = sim.check_pose(arm, q)
        if bad: raise SimulationError(f'PLAN_FAILED: {bad[0]}')
        qs.append(q)
    qs = np.array(qs); duration = duration or max(1., np.linalg.norm(target - start) / .065)
    steps = max(1, round(duration / dtc))
    for j in range(1, steps + 1):
        u = j / steps; u = 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5
        idx = min(int(u * n), n - 1); f = u * n - idx; arm.command((1 - f) * qs[idx] + f * qs[idx + 1]); tick(sim, 'move')
    for _ in range(20): tick(sim, 'settle')
    err = float(np.linalg.norm(arm.pose()[0] - target))
    if err > .006: raise SimulationError(f'TRACKING_ERROR {err:.4f}')
    return err


def oracle_center(sim):
    p, _ = sim.nodes(); return p.mean(0), float(p[:, 2].max())


t_start = time.perf_counter()
try:
    sim = IsaacCuttingSim(cfg, arms=('right',), with_tissue=True, cameras=(), init_poses=True, velocity_source=args.velocity_source)
    s = sim; arm = s.right
    c, top = oracle_center(s)
    res['events'].append(('align', move(s, arm, [c[0], c[1], top + .025])))
    # --- zero commanded motion inside the process zone: no damage
    move(s, arm, [c[0], c[1], top + .002], duration=1.5)
    s.cut_enabled = True; d0 = s.tissue.energy.sum(); hold_start = len(step_log)
    hold_trace = []
    T = s.tissue; a_, b_ = T.seams.T
    for _ in range(round(2. / dtc)):
        tick(s, 'hold_in_zone')
        pn, vn = s.nodes(); kp_, _ = arm.pose(); kv_, _ = arm.tcp_velocity()
        mids = (pn[a_] + pn[b_]) / 2; top_links = np.argsort(-mids[:, 2])[:cfg.nx]
        hold_trace.append([s.data.time, kp_[2], float(mids[top_links, 2].mean()), float(kv_[2]),
                           float(T.traction[:, 1].sum()), float(np.abs(T.traction).max()), float(T.energy.sum()),
                           float(s.contact_force(arm, False)[2])])
    res['hold_trace_cols'] = ['t', 'knife_z', 'top_seam_mid_z', 'knife_vz', 'sum_traction_z', 'max_abs_traction', 'energy_sum', 'wrist_fz']
    res['hold_trace'] = hold_trace
    res['hold_in_zone_fracture_energy_J'] = float(s.tissue.energy.sum() - d0)
    res['hold_in_zone_max_knife_speed'] = max(r[3] for r in step_log[hold_start:])
    res['hold_in_zone_damage_max'] = float(s.tissue.damage.max())
    res['hold_in_zone_contact_force_z'] = float(s.contact_force(arm, False)[2])
    # --- cut (same control law as SkillExecutor.do_cut, oracle tracking)
    feed = Admittance(cfg.target_force, cfg.force_gain, cfg.feed_limit, cfg.retract_limit, cfg.filter_tau)
    ref = arm.pose()[0].copy(); c, _ = oracle_center(s); center_x = c[0]; bottom = cfg.table_z + .002; y0 = c[1]
    on_bottom = 0; t_cut0 = s.data.time; t_sep = None; peak_mat = 0.
    for j in range(round(cfg.cut_timeout / dtc)):
        if j % max(1, cfg.control_hz // cfg.camera_hz) == 0:
            c, _ = oracle_center(s)
            if abs(c[1] - y0) > .012: raise SimulationError('TISSUE_SLIP')
        ref[1] += float(np.clip(c[1] - ref[1], -.015 * dtc, .015 * dtc))
        f = float(s.contact_force(arm)[2]); speed = feed.update(f, dtc)
        ref[2] = max(bottom, ref[2] - speed * dtc)
        ref[0] = center_x + cfg.saw_amplitude * np.sin(2 * np.pi * cfg.saw_hz * j * dtc)
        if not arm.servo(ref): raise SimulationError('CUT_IK_FAILED')
        tick(s, 'cut'); peak_mat = max(peak_mat, float(np.linalg.norm(s.tissue.last_knife_force)))
        actual = arm.pose()[0]; s.max_lateral_error = max(s.max_lateral_error, abs(actual[1] - c[1]))
        if abs(actual[1] - c[1]) > cfg.max_lateral_error: raise SimulationError('LATERAL_DEVIATION')
        if t_sep is None and s.tissue.separated: t_sep = s.data.time - t_cut0
        if ref[2] <= bottom + 1e-6: on_bottom += 1
        if on_bottom * dtc >= 2.: break
    s.cut_enabled = False
    res['cut_duration_s'] = s.data.time - t_cut0; res['time_to_full_separation_s'] = t_sep
    p, _ = arm.pose(); move(s, arm, [p[0], p[1], max(p[2], cfg.table_z + .11)], duration=2.)
    res['broken_fraction'] = s.tissue.broken_fraction; res['separated'] = s.tissue.separated
    res['peak_wrist_force_norm_N'] = s.peak_force; res['peak_abs_wrist_fz_N'] = s.peak_abs_z
    res['peak_material_knife_force_N'] = peak_mat; res['max_lateral_error_m'] = s.max_lateral_error
    L = np.array(step_log)
    dE = L[:, 1]; work = L[:, 2]; spd = L[:, 3]; en = L[:, 4]
    res['energy_equals_logged_work_max_abs_err_J'] = float(np.max(np.abs(dE - work)))
    res['steps_with_damage_increase'] = int(np.sum(dE > 0))
    res['damage_steps_with_cut_disabled'] = int(np.sum((dE > 0) & (en == 0)))
    res['damage_steps_with_knife_speed_lt_1e-4'] = int(np.sum((dE > 0) & (spd < 1e-4)))
    res['min_knife_speed_on_damage_steps_m_s'] = float(spd[dE > 0].min()) if np.any(dE > 0) else None
    res['physics_steps'] = len(L); res['wall_s'] = time.perf_counter() - t_start
    res['checks']['zero_motion_zero_damage'] = res['hold_in_zone_fracture_energy_J'] < 1e-6 * s.tissue.critical_energy
    res['checks']['damage_only_from_fracture_work'] = res['energy_equals_logged_work_max_abs_err_J'] < 1e-12 and res['damage_steps_with_cut_disabled'] == 0
    res['checks']['damage_only_with_knife_motion'] = res['damage_steps_with_knife_speed_lt_1e-4'] == 0
    res['checks']['full_separation'] = bool(s.tissue.separated)
    res['checks']['force_below_limit'] = s.peak_force < cfg.max_force
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception as e:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
    try:
        res['broken_fraction'] = sim.tissue.broken_fraction; res['peak_wrist_force_norm_N'] = sim.peak_force
    except Exception: pass
try:
    rows = sim.rows
    with (RESULTS / f'stage4_{TAG}_dt{args.dt:g}.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
except Exception: pass
write_result(f'stage4_{TAG}_dt{args.dt:g}', res)
app.close()
