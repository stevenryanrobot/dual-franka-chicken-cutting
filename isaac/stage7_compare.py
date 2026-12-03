"""Stage 7: compare MuJoCo (dualcut run) and Isaac (stage5) on the same
configs.  Metrics are computed identically from both timeseries CSVs.
Run with the project venv python.  Output: isaac/results/stage7.json, .md"""
import csv, json
from pathlib import Path
import numpy as np

H = Path(__file__).resolve().parent; R = H / 'results'; S = R / 'stage7'


def metrics(rows, summary):
    t = np.array([float(r['t']) for r in rows]); ph = [r['phase'] for r in rows]
    bf = np.array([float(r['broken_fraction']) for r in rows])
    cut = np.array([p == 'cut' for p in ph])
    fz = np.array([float(r['force_z']) for r in rows]); hz = np.array([float(r['hold_force_z']) for r in rows])
    out = {'success': summary.get('success'), 'failure': summary.get('failure') or summary.get('error', '')[:200] or None,
           'broken_fraction_final': float(bf[-1]) if len(bf) else None,
           'episode_sim_s': float(summary.get('sim_seconds')) if summary.get('sim_seconds') is not None else None,
           'peak_knife_force_norm_N_1kHz': summary.get('peak_force_norm_N'), 'peak_hold_force_norm_N_1kHz': summary.get('peak_hold_force_norm_N'),
           'max_lateral_error_m': summary.get('max_lateral_error_m')}
    if cut.any():
        tc = t[cut]; out['cut_phase_s'] = float(tc[-1] - tc[0])
        sep = np.flatnonzero(cut & (bf >= 1.0))
        out['time_to_full_separation_s'] = float(t[sep[0]] - tc[0]) if len(sep) else None
        out['knife_fz_cut_mean_N'] = float(fz[cut].mean()); out['knife_fz_cut_p95_abs_N'] = float(np.percentile(np.abs(fz[cut]), 95))
        out['hold_fz_cut_mean_N'] = float(hz[cut].mean()); out['hold_fz_cut_std_N'] = float(hz[cut].std())
        b50 = np.flatnonzero(cut & (bf >= .5)); out['time_to_50pct_s'] = float(t[b50[0]] - tc[0]) if len(b50) else None
    return out


def load_csv(p):
    with open(p) as f:
        return list(csv.DictReader(f))


res = {'stage': 7, 'configs': {}, 'notes': []}
for c in ('default', 'half_step', 'noisy', 'stiffer', 'default_rgbd'):
    m_dir = S / f'mujoco_{c}'; i_json = R / f'stage5_stage7_isaac_{c}.json'; i_csv = R / f'stage5_stage7_isaac_{c}.csv'
    entry = {}
    if (m_dir / 'summary.json').exists():
        ms = json.loads((m_dir / 'summary.json').read_text())
        entry['mujoco'] = metrics(load_csv(m_dir / 'timeseries.csv'), ms); entry['mujoco']['version'] = ms.get('mujoco')
        entry['mujoco']['verification'] = ms.get('verification')
    if i_json.exists():
        js = json.loads(i_json.read_text())
        entry['isaac'] = metrics(load_csv(i_csv) if i_csv.exists() else [], js) if i_csv.exists() else {'success': False, 'failure': js.get('error')}
        entry['isaac']['version'] = js['provenance']['isaac_sim']; entry['isaac']['velocity_source'] = js.get('velocity_source')
        entry['isaac']['verification'] = js.get('verification_mode'); entry['isaac']['wall_s'] = js.get('wall_seconds')
    if 'mujoco' in entry and 'isaac' in entry:
        d = {}
        for k in ('peak_knife_force_norm_N_1kHz', 'peak_hold_force_norm_N_1kHz', 'time_to_full_separation_s', 'cut_phase_s', 'knife_fz_cut_mean_N', 'hold_fz_cut_mean_N', 'episode_sim_s'):
            a, b = entry['mujoco'].get(k), entry['isaac'].get(k)
            if a is not None and b is not None and a != 0:
                d[k] = {'mujoco': a, 'isaac': b, 'isaac_minus_mujoco_rel': (b - a) / abs(a)}
        entry['diff'] = d
    res['configs'][c] = entry
both = [e for e in res['configs'].values() if 'mujoco' in e and 'isaac' in e]
res['checks'] = {'all_configs_run_on_both': len(both) == 5,
                 'same_task_outcome_all': all(bool(e['mujoco']['success']) == bool(e['isaac']['success']) for e in both)}
res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
res['notes'] += ['Isaac Sim 5.1.0-rc.19 (PhysX 5, CPU, TGS) vs MuJoCo 4.1.0 (implicitfast, Newton).',
                 'Same Config, same Tissue model code, same SkillExecutor/RulePlanner/Admittance code; engine-specific: rigid contact model '
                 '(PhysX hard contacts + friction combine max vs MuJoCo soft solref .006), joint drives (PhysX implicit PD from Menagerie gains), '
                 'gravity compensation (PhysX gravity+Coriolis compensation forces vs MuJoCo qfrc_bias), wrist sensor (incoming joint force vs site '
                 'force/torque sensor), velocity for the material (displacement velocity vs mj_objectVelocity), preflight collision check '
                 '(kinematic proxy vs MuJoCo collision query).']
(R / 'stage7.json').write_text(json.dumps(res, indent=2) + '\n')
lines = ['| config | engine | success | broken | peak knife |F| (N) | peak pad |F| (N) | t sep (s) | knife Fz cut mean (N) | pad Fz cut mean (N) | episode (s) |', '|---|---|---|---|---|---|---|---|---|---|']
for c, e in res['configs'].items():
    for eng in ('mujoco', 'isaac'):
        if eng in e:
            m = e[eng]; f = lambda k: ('%.3f' % m[k]) if isinstance(m.get(k), (int, float)) else str(m.get(k))
            lines.append(f"| {c} | {eng} | {m.get('success')} | {f('broken_fraction_final')} | {f('peak_knife_force_norm_N_1kHz')} | {f('peak_hold_force_norm_N_1kHz')} | {f('time_to_full_separation_s')} | {f('knife_fz_cut_mean_N')} | {f('hold_fz_cut_mean_N')} | {f('episode_sim_s')} |")
(R / 'stage7.md').write_text('\n'.join(lines) + '\n'); print('\n'.join(lines)); print(res['checks'], res['status'])
