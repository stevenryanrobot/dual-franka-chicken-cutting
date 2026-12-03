"""Combine stage 4 runs -> results/stage4.json (run with project .venv python)."""
import json
from pathlib import Path
R = Path(__file__).resolve().parent / 'results'
L = lambda n: json.loads((R / n).read_text())
keys = ('status', 'checks', 'peak_wrist_force_norm_N', 'peak_material_knife_force_N', 'time_to_full_separation_s', 'broken_fraction',
        'hold_in_zone_fracture_energy_J', 'hold_in_zone_contact_force_z', 'max_lateral_error_m', 'wall_s')
runs = {n: {k: L(f'{n}.json').get(k) for k in keys} for n in ('stage4_dispvel_dt0.001', 'stage4_dispvel_dt0.0005', 'stage4_physxvel_dt0.001', 'stage4_physxvel_dt0.0005')}
a, b = runs['stage4_dispvel_dt0.001'], runs['stage4_dispvel_dt0.0005']
rel = abs(a['peak_wrist_force_norm_N'] - b['peak_wrist_force_norm_N']) / b['peak_wrist_force_norm_N']
res = {'stage': 4, 'adopted_velocity_source': 'displacement', 'runs': runs, 'half_step_peak_force_rel_diff': rel,
       'checks': {'dispvel_dt1ms_pass': a['status'] == 'PASS', 'dispvel_dt0.5ms_pass': b['status'] == 'PASS', 'half_step_peak_force_within_15pct': rel < .15,
                  'half_step_same_outcome': a['broken_fraction'] == b['broken_fraction'] == 1.0},
       'note': ('physx-reported velocities (boss instruction) also cut and converge (2.193 vs 2.199 N) but FAIL zero-motion-zero-damage at 0.5 ms: '
                'PhysX reports ~0.5-1.5 mm/s TCP velocity for a static, loaded tool (isaac/results/probe_velocity.json), the process zone integrates it '
                'into traction (0.8-1.1 N) and yields with no knife motion. displacement velocity = (x_{n+1}-x_n)/dt = the velocity PhysX integrated.')}
res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
(R / 'stage4.json').write_text(json.dumps(res, indent=2) + '\n'); print(json.dumps(res, indent=1)[:1500])
