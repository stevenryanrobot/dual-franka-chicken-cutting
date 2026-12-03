"""Combine stage3_dt0.001 / stage3_dt0.0005 -> stage3.json (plain python)."""
import json, numpy as np
from pathlib import Path
R = Path(__file__).resolve().parent / 'results'
a = json.loads((R / 'stage3_dt0.001.json').read_text()); b = json.loads((R / 'stage3_dt0.0005.json').read_text())
pa = np.array(a['node_positions_final']); pb = np.array(b['node_positions_final'])
diff = np.linalg.norm(pa - pb, axis=1)
res = {'stage': 3, 'runs': {'dt_1ms': {k: a[k] for k in ('status', 'checks', 'sag_top_z_m', 'centroid_drift_1s_to_end_m', 'steps_per_wall_s')},
                            'dt_0.5ms': {k: b[k] for k in ('status', 'checks', 'sag_top_z_m', 'centroid_drift_1s_to_end_m', 'steps_per_wall_s')}},
       'half_step_max_node_position_diff_m': float(diff.max()), 'half_step_sag_diff_m': abs(a['sag_top_z_m'] - b['sag_top_z_m']),
       'criterion': 'final node positions after 5 s differ < 0.2 mm (5.7% of node radius) between dt=1 ms and 0.5 ms'}
res['checks'] = {'dt_1ms_pass': a['status'] == 'PASS', 'dt_0.5ms_pass': b['status'] == 'PASS', 'half_step_converged': res['half_step_max_node_position_diff_m'] < 2e-4}
res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
(R / 'stage3.json').write_text(json.dumps(res, indent=2) + '\n'); print(json.dumps(res, indent=1))
