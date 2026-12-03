"""Stage 2: known world loads at the knife; wrist F/T from Isaac
ArticulationView.get_link_incoming_joint_force() (fixed tool-mount joint,
child frame at the wrist flange).  Checks static bias, force sign/magnitude,
offset-load moment.  Output: isaac/results/stage2.json"""
from _common import start_app, write_result, provenance, log
app = start_app()
import numpy as np
from dualcut.config import Config
from dualcut.isaac.backend import IsaacCuttingSim

cfg = Config()
res = {'stage': 2, 'provenance': provenance(cfg), 'checks': {}, 'sensor_api':
       'omni.physics.tensors ArticulationView.get_link_incoming_joint_force() row "tool" (fixed mount joint, child frame at wrist, tool orientation) -> rotated to world; contact = bias - measured',
       'load_api': 'ArticulationView.apply_forces_and_torques_at_position(is_global=True) on tool link'}
try:
    sim = IsaacCuttingSim(cfg, arms=('right',), with_tissue=False, cameras=(), init_poses=True)
    arm = sim.right
    hand_L = sim.link_names.index('hand')
    bias = sim.force_bias['right_']; tbias = sim.torque_bias['right_']
    res['static_bias_force_world_N'] = bias; res['static_bias_torque_world_Nm'] = tbias
    tool_weight = .18 * 9.81
    res['expected_bias'] = 'tool weight %.4f N carried by mount joint (+z on child)' % tool_weight
    res['checks']['static_bias_is_tool_weight'] = bool(np.allclose(bias, [0, 0, tool_weight], atol=.02 * tool_weight + 1e-3))
    # zero-load noise after bias removal
    vals = []
    for _ in range(300): sim.step(); vals.append(sim.contact_force(arm, False))
    res['unloaded_contact_force_std_N'] = np.std(vals, axis=0); res['unloaded_contact_force_mean_N'] = np.mean(vals, axis=0)
    cases = []
    loads = [('up_3N', [0, 0, 3.], [0, 0, 0]), ('down_2N', [0, 0, -2.], [0, 0, 0]), ('x_2N', [2., 0, 0], [0, 0, 0]),
             ('y_-2N', [0, -2., 0], [0, 0, 0]), ('up_3N_at_blade_tip', [0, 0, 3.], [.08, 0, 0]),
             ('y_2N_at_blade_tip_low', [0, 2., 0], [.06, 0, -.0])]
    for name, F, off in loads:
        F = np.array(F); p, R = arm.pose(); pt = p + R @ np.array(off)
        sim.extra_wrench = ('right', F, np.zeros(3), pt)
        meas = []; mt = []
        for k in range(1000):
            sim.step()
            if k >= 500:
                meas.append(sim.contact_force(arm, False)); mt.append(sim.contact_torque(arm))
                pt = arm.pose()[0] + arm.pose()[1] @ np.array(off); sim.extra_wrench = ('right', F, np.zeros(3), pt)
        sim.extra_wrench = None
        f = np.mean(meas, axis=0); t = np.mean(mt, axis=0)
        wrist = sim._link_tf[0, hand_L, :3].astype(float)
        t_exp = np.cross(pt - wrist, F)
        ferr = np.linalg.norm(f - F) / np.linalg.norm(F); terr = np.linalg.norm(t - t_exp) / max(np.linalg.norm(t_exp), 1e-9)
        cases.append({'name': name, 'applied_world_N': F, 'measured_world_N': f, 'rel_err': ferr,
                      'sign_ok': bool(np.dot(f, F) > 0), 'expected_torque_about_wrist_Nm': t_exp, 'measured_torque_Nm': t,
                      'torque_rel_err': terr, 'torque_abs_err_Nm': float(np.linalg.norm(t - t_exp)),
                      'torque_ok': bool(np.linalg.norm(t - t_exp) < max(.05 * np.linalg.norm(t_exp), 1e-3)), 'tool_deflection_m': float(np.linalg.norm(arm.pose()[0] - p))})
        log(name, f, t, t_exp)
        for _ in range(500): sim.step()
    res['cases'] = cases
    res['checks']['force_sign_all'] = all(c['sign_ok'] for c in cases)
    res['checks']['force_rel_err_lt_3pct'] = all(c['rel_err'] < .03 for c in cases)
    res['checks']['moment_err_lt_max(5pct,1mNm)'] = all(c['torque_ok'] for c in cases)
    vals = []
    for _ in range(300): sim.step(); vals.append(sim.contact_force(arm, False))
    res['after_unload_residual_N'] = np.mean(vals, axis=0)
    res['checks']['returns_to_zero_after_unload'] = float(np.linalg.norm(res['after_unload_residual_N'])) < .03
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
write_result('stage2', res)
app.close()
