"""Stage 1: empty scene + single Panda articulation, collision-free motion,
control interface units.  Output: isaac/results/stage1.json"""
import time
from _common import start_app, write_result, provenance, log
app = start_app()
import numpy as np
from dualcut.config import Config
from dualcut.isaac.backend import IsaacCuttingSim

cfg = Config()
res = {'stage': 1, 'provenance': provenance(cfg), 'checks': {}}
try:
    sim = IsaacCuttingSim(cfg, arms=('right',), with_tissue=False, cameras=(), init_poses=False)
    arm = sim.right; kin = arm.kin
    res['dofs'] = int(sim.art.max_dofs); res['links'] = sim.link_names
    res['dof_types'] = sim.art.get_dof_types().tolist() if hasattr(sim.art, 'get_dof_types') else None
    # 1. model consistency: PhysX link poses vs the MJCF kinematic model
    rng = np.random.default_rng(1); errs_p = []; errs_R = []
    for _ in range(10):
        q = rng.uniform(kin.low, kin.high); sim.set_arm_state('right', q)
        for name in ('link3', 'link7', 'hand', 'tool'):
            L = sim.link_names.index(name); tf = sim._link_tf[0, L]
            pk, Rk = kin.link_poses(q)[name]
            from dualcut.isaac.backend import _xyzw_to_R
            errs_p.append(np.linalg.norm(tf[:3] - pk)); errs_R.append(np.linalg.norm(_xyzw_to_R(tf[3:]) - Rk))
    res['fk_max_pos_err_m'] = max(errs_p); res['fk_max_rot_err'] = max(errs_R)
    res['checks']['fk_matches_mjcf_model'] = max(errs_p) < 1e-4 and max(errs_R) < 1e-3
    # 2. units: dof positions/targets in rad -- set a target 0.2 rad away on joint 1 and settle
    q0 = sim.HOME.copy(); sim.set_arm_state('right', q0)
    q1 = q0.copy(); q1[0] += 0.2; arm.command(q1); sim.step_many(2.0)
    res['unit_step_joint1_reached_rad'] = float(sim.data.qpos[arm.qidx][0] - q0[0])
    res['checks']['joint_target_units_rad'] = abs(res['unit_step_joint1_reached_rad'] - 0.2) < 2e-3
    # 3. gravity-compensated hold at an IK pose above the board
    target = np.array([cfg.center_x, .16, cfg.table_z + .12])
    q, ok = arm.solve(target, max_iter=400); res['ik_ok'] = bool(ok)
    sim.set_arm_state('right', q); sim.step_many(.4); p_start = arm.pose()[0]
    sim.step_many(2.0); p_end = arm.pose()[0]
    res['hold_drift_m'] = float(np.linalg.norm(p_end - p_start))
    res['hold_err_to_target_m'] = float(np.linalg.norm(p_end - target))
    res['checks']['hold_drift_lt_0.5mm'] = res['hold_drift_m'] < 5e-4
    # 4. joint-driven Cartesian move (same min-jerk joint interpolation as SkillExecutor.move)
    start = arm.pose()[0]; goal = start + np.array([.05, -.04, .06]); n = 12; qs = [sim.data.qpos[arm.qidx].copy()]
    for a in np.linspace(0, 1, n + 1)[1:]:
        qq, ok = arm.solve(start + a * (goal - start), seed=qs[-1]); assert ok; qs.append(qq)
    qs = np.array(qs); steps = 200; vel_err = []; bad_contacts = []; t0 = time.perf_counter()
    for j in range(1, steps + 1):
        u = j / steps; u = 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5
        idx = min(int(u * n), n - 1); f = u * n - idx; arm.command((1 - f) * qs[idx] + f * qs[idx + 1])
        for _ in range(10):
            p_prev = arm.pose()[0]; sim.step(); p_now = arm.pose()[0]
            v_tcp, _ = arm.tcp_velocity(); fd = (p_now - p_prev) / cfg.dt
            if np.linalg.norm(fd) > .02: vel_err.append(np.linalg.norm(v_tcp - fd) / np.linalg.norm(fd))
        bad_contacts += sim.forbidden_contacts()
    wall = time.perf_counter() - t0
    for _ in range(200): sim.step()
    res['move_final_err_m'] = float(np.linalg.norm(arm.pose()[0] - goal))
    res['checks']['move_tracking_lt_6mm'] = res['move_final_err_m'] < .006
    res['tcp_velocity_vs_fd_median_rel_err'] = float(np.median(vel_err)) if vel_err else None
    res['checks']['tcp_velocity_consistent'] = bool(vel_err) and np.median(vel_err) < .05
    res['forbidden_contacts'] = bad_contacts[:5]; res['checks']['no_forbidden_contacts'] = not bad_contacts
    res['physics_steps_per_wall_s_arm_only'] = 2000 / wall
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception as e:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
write_result('stage1', res)
app.close()
