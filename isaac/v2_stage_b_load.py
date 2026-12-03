"""v2 stage b: knife_6 / press-plate tools on the Isaac articulations --
FK vs MuJoCo planning model, static bias = new tool weight, known loads.

Wrist F/T: incoming joint force of the 'tool' link (fixed mount joint whose
child frame is the MuJoCo '<side>_wrist' site = A50 flange point), rotated to
world, contact = bias - measured.  Loads applied with
ArticulationView.apply_forces_and_torques_at_position at TCP / blade tip /
heel / pad corner.  Expected torque about the wrist site = (p - wrist) x F.
Output: isaac/results/v2_b_load.json"""
from _common import start_app, write_result, provenance, log
app = start_app()
import numpy as np
import mujoco as mj
from v2_common import v2_config
from dualcut.isaac.backend_v2 import IsaacV2Sim
cfg = v2_config()
res = {'stage': 'v2_b_load', 'provenance': provenance(cfg), 'checks': {},
       'sensor_api': 'ArticulationView.get_link_incoming_joint_force() row "tool" (fixed mount joint, child frame at MuJoCo <side>_wrist site, tool orientation) -> world; contact = bias - measured',
       'load_api': 'ArticulationView.apply_forces_and_torques_at_position(is_global=True) on the tool link'}
try:
    sim = IsaacV2Sim(cfg, cameras=())
    m = sim.model; d = mj.MjData(m); d.qpos[:] = sim.data.qpos; mj.mj_forward(m, d)
    fk = {}
    for arm in (sim.left, sim.right):
        for li, ln in enumerate(sim.link_names):
            fk[arm.prefix + ln] = float(np.linalg.norm(sim._link_tf[arm.i, li, :3] - d.xpos[m.body(arm.prefix + ln).id]))
        sid = m.site(arm.prefix + 'tcp').id
        fk[arm.prefix + 'tcp_pos'] = float(np.linalg.norm(arm.pose()[0] - d.site_xpos[sid]))
        fk[arm.prefix + 'tcp_rot_fro'] = float(np.linalg.norm(arm.pose()[1] - d.site_xmat[sid].reshape(3, 3)))
    res['fk_err_vs_mujoco'] = fk; res['checks']['fk_tcp_matches_mujoco_lt_10um'] = max(fk.values()) < 1e-5
    res['tool_mass_kg'] = {s: float(m.body_mass[m.body(s + '_tool').id]) for s in ('left', 'right')}
    res['static_bias_force_world_N'] = dict(sim.force_bias); res['static_bias_torque_world_Nm'] = dict(sim.torque_bias)
    for s, a in (('right', sim.right), ('left', sim.left)):
        w = res['tool_mass_kg'][s] * 9.81
        res['checks'][f'{s}_bias_is_tool_weight_1pct'] = bool(np.allclose(sim.force_bias[a.prefix], [0, 0, w], atol=.01 * w))
    vals = []
    for _ in range(300):
        sim.step(); vals.append(np.r_[sim.contact_force(sim.right, False), sim.contact_force(sim.left, False)])
    res['unloaded_contact_force_mean_N'] = np.mean(vals, 0); res['unloaded_contact_force_std_N'] = np.std(vals, 0)
    cases = []
    loads = [('right', 'tcp_up_3N', [0, 0, 3.], [0, 0, 0]), ('right', 'tcp_down_2N', [0, 0, -2.], [0, 0, 0]),
             ('right', 'tcp_x_2N', [2., 0, 0], [0, 0, 0]), ('right', 'tcp_y_-2N', [0, -2., 0], [0, 0, 0]),
             ('right', 'tip_up_3N', [0, 0, 3.], [.12, 0, .009]), ('right', 'heel_y_2N', [0, 2., 0], [-.05, 0, .001]),
             ('left', 'pad_up_2N', [0, 0, 2.], [0, 0, 0]), ('left', 'pad_corner_up_2N', [0, 0, 2.], [.04, .015, 0])]
    for side, name, F, off in loads:
        a = sim.arm[side]; F = np.array(F, float); off = np.array(off, float)
        p0 = a.pose()[0]; meas = []; mt = []; pts = []
        for k in range(1000):
            p, R = a.pose(); pt = p + R @ off
            sim.extra_wrench = (side, F, np.zeros(3), pt); sim.step()
            if k >= 500:
                meas.append(sim.contact_force(a, False)); mt.append(sim.contact_torque(a)); pts.append(pt)
        sim.extra_wrench = None
        f = np.mean(meas, 0); t = np.mean(mt, 0); pt = np.mean(pts, 0)
        sid = m.site(a.prefix + 'wrist').id
        p, R = a.pose(); wrist = p + R @ m.site_pos[sid]
        t_exp = np.cross(pt - wrist, F)
        ferr = np.linalg.norm(f - F) / np.linalg.norm(F)
        c = {'arm': side, 'name': name, 'applied_world_N': F, 'offset_tool_m': off, 'measured_world_N': f, 'rel_err': ferr,
             'sign_ok': bool(np.dot(f, F) > 0), 'expected_torque_about_wrist_Nm': t_exp, 'measured_torque_Nm': t,
             'torque_abs_err_Nm': float(np.linalg.norm(t - t_exp)),
             'torque_ok': bool(np.linalg.norm(t - t_exp) < max(.05 * np.linalg.norm(t_exp), 1e-3)),
             'tool_deflection_m': float(np.linalg.norm(a.pose()[0] - p0))}
        cases.append(c); log(name, f, t, t_exp)
        for _ in range(500):
            sim.step()
    res['cases'] = cases
    res['checks']['force_sign_all'] = all(c['sign_ok'] for c in cases)
    res['checks']['force_rel_err_lt_3pct'] = all(c['rel_err'] < .03 for c in cases)
    res['checks']['moment_err_lt_max(5pct,1mNm)'] = all(c['torque_ok'] for c in cases)
    vals = []
    for _ in range(300):
        sim.step(); vals.append(np.r_[sim.contact_force(sim.right, False), sim.contact_force(sim.left, False)])
    res['after_unload_residual_N'] = np.mean(vals, 0)
    res['checks']['returns_to_zero_after_unload'] = float(np.abs(res['after_unload_residual_N']).max()) < .03
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
write_result('v2_b_load', res)
app.close()
