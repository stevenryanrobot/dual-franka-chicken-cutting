"""v2 stages e/f summary (no Isaac needed; run with ../.venv/bin/python).

e: Isaac step-halving -- peak knife wrist |F| (1 kHz, all physics steps) and
   episode duration, dt 1 ms vs 0.5 ms, 15 % gate (unchanged, no filtering).
   Same gate for the single-knife stage c pair if present.  MuJoCo's own
   pair is listed for reference.
f: Isaac vs MuJoCo on the same config (fillet + knife6): success, separation
   time, peak knife force, pad force.
Output: results/v2_ef_compare.json + .md"""
import json, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; R = HERE / 'results'
sys.path.insert(0, str(HERE))
from v2_common import rel


SRC = ('skills.py', 'vision.py', 'control.py', 'fillet_tissue.py', 'agent.py', 'tools.py', 'meatrender.py', 'scene.py', 'config.py')


def sha(X):
    d = X.get('source_sha256') or X.get('provenance', {})
    return tuple(d.get(f'sha256_{f}') for f in SRC)


def load(name):
    p = R / f'{name}.json'
    return json.loads(p.read_text()) if p.exists() else None


out = {'e': {}, 'f': {}}
md = ['# Isaac v2 (knife_6 + chicken breast): step halving (e) and MuJoCo comparison (f)', '']
# ---------------- e
DT_PAIRS = [('0.001', '0.0005'), ('0.0005', '0.00025')]
pairs = [(f'dual_arm_oracle {a}->{b}', f'v2_d_oracle_dt{a}_seed0', f'v2_d_oracle_dt{b}_seed0', 'peak_force_norm_N', 'sim_seconds') for a, b in DT_PAIRS] + \
        [(f'single_knife {a}->{b}', f'v2_c_single_cut_dt{a}', f'v2_c_single_cut_dt{b}', 'peak_wrist_force_norm_N', None) for a, b in DT_PAIRS]
md += ['## e: Isaac step halving (gate 15 %, peak |F| over every physics step, no filtering)', '',
       '| case | dt peak |F| (N) | dt/2 peak |F| (N) | rel diff | duration dt / dt/2 (s) | duration rel diff | separated both | same source | verdict |', '|---|---|---|---|---|---|---|---|---|']
for name, a, b, key, dkey in pairs:
    A, B = load(a), load(b)
    if not A or not B:
        out['e'][name] = 'NOT_TESTED (missing ' + ', '.join(x for x, y in ((a, A), (b, B)) if not y) + ')'
        continue
    d = {'peak_1ms_N': A.get(key), 'peak_05ms_N': B.get(key), 'peak_rel_diff': rel(B[key], A[key])}
    if dkey:
        d['duration_1ms_s'] = A[dkey]; d['duration_05ms_s'] = B[dkey]; d['duration_rel_diff'] = rel(B[dkey], A[dkey])
    ma, mb = A.get('metrics', {}), B.get('metrics', {})
    d['separation_after_cut_start_s'] = [ma.get('separation_after_cut_start_s'), mb.get('separation_after_cut_start_s')]
    d['separated_both'] = bool(A.get('separated') and B.get('separated'))
    d['same_source'] = sha(A) == sha(B)
    d['pass'] = d['peak_rel_diff'] < .15 and d['separated_both'] and (not dkey or d['duration_rel_diff'] < .15)
    out['e'][name] = d
    md.append(f"| {name} | {d['peak_1ms_N']:.3f} | {d['peak_05ms_N']:.3f} | {100 * d['peak_rel_diff']:.1f} % | "
              + (f"{d['duration_1ms_s']:.2f} / {d['duration_05ms_s']:.2f} | {100 * d['duration_rel_diff']:.1f} % |" if dkey else '– | – |')
              + f" {d['separated_both']} | {d['same_source']} | {'PASS' if d['pass'] else 'FAIL'} |")
for a, b in DT_PAIRS:
    A, B = load(f'v2_mujoco_oracle_dt{a}'), load(f'v2_mujoco_oracle_dt{b}')
    if A and B:
        out['e'][f'mujoco_reference {a}->{b}'] = d = {'peak_1_N': A['peak_force_norm_N'], 'peak_half_N': B['peak_force_norm_N'],
                                                     'peak_rel_diff': rel(B['peak_force_norm_N'], A['peak_force_norm_N'])}
        md += ['', f"MuJoCo reference dt {a} -> {b}: peak |F| {d['peak_1_N']:.3f} vs {d['peak_half_N']:.3f} N, rel diff {100 * d['peak_rel_diff']:.1f} %."]
# ---------------- f
md += ['', '## f: Isaac vs MuJoCo, same config (fillet + knife6, seed 0)', '',
       '| config | engine | success | sim end (s) | separated at (s) | sep. after cut start (s) | peak knife |F| (N) | knife |F| p95 cut (N) | pad Fz mean cut (N) | pad |F| peak (N) |',
       '|---|---|---|---|---|---|---|---|---|---|']
for cfgname in [f'{v}_dt{d}' for v in ('oracle', 'rgbd') for d in ('0.001', '0.0005', '0.00025')]:
    I, M = load(f'v2_d_{cfgname}_seed0'), load(f'v2_mujoco_{cfgname}')
    if not I and not M:
        continue
    row = {}
    for eng, X in (('isaac', I), ('mujoco', M)):
        if not X:
            row[eng] = 'NOT_RUN'; md.append(f'| {cfgname} | {eng} | NOT_RUN | | | | | | | |'); continue
        m = X.get('metrics', {})
        row[eng] = {'success': X.get('success'), 'sim_seconds': X.get('sim_seconds'), 't_separated_s': m.get('t_separated_s'),
                    'separation_after_cut_start_s': m.get('separation_after_cut_start_s'), 'peak_force_norm_N': X.get('peak_force_norm_N'),
                    'knife_force_norm_cut_p95_N': m.get('knife_force_norm_cut_p95_N'), 'pad_force_z_cut_mean_N': m.get('pad_force_z_cut_mean_N'),
                    'peak_hold_force_norm_N': X.get('peak_hold_force_norm_N'), 'verify_log': X.get('verify_log')}
        r_ = row[eng]; f = lambda v, p=2: '–' if v is None else f'{v:.{p}f}'
        md.append(f"| {cfgname} | {eng} | {r_['success']} | {f(r_['sim_seconds'])} | {f(r_['t_separated_s'])} | {f(r_['separation_after_cut_start_s'])} | "
                  f"{f(r_['peak_force_norm_N'], 3)} | {f(r_['knife_force_norm_cut_p95_N'], 3)} | {f(r_['pad_force_z_cut_mean_N'], 3)} | {f(r_['peak_hold_force_norm_N'], 3)} |")
    if I and M:
        row['same_source'] = sha(I) == sha(M)
        row['source_mismatch'] = [f for f, x, y in zip(SRC, sha(I), sha(M)) if x != y]
        md.append(f"| {cfgname} | source files identical ({', '.join(SRC)}): {row['same_source']} {row['source_mismatch'] or ''} | | | | | | | | |")
    if isinstance(row.get('isaac'), dict) and isinstance(row.get('mujoco'), dict):
        i, m = row['isaac'], row['mujoco']
        row['isaac_minus_mujoco'] = {'peak_force_rel': (i['peak_force_norm_N'] - m['peak_force_norm_N']) / m['peak_force_norm_N'],
                                     'separation_after_cut_start_s': (i['separation_after_cut_start_s'] - m['separation_after_cut_start_s'])
                                     if None not in (i['separation_after_cut_start_s'], m['separation_after_cut_start_s']) else None,
                                     'pad_force_z_cut_mean_N': (i['pad_force_z_cut_mean_N'] or 0) - (m['pad_force_z_cut_mean_N'] or 0),
                                     'peak_hold_force_rel': (i['peak_hold_force_norm_N'] - m['peak_hold_force_norm_N']) / m['peak_hold_force_norm_N'],
                                     'both_success': bool(i['success'] and m['success'])}
    out['f'][cfgname] = row
md += ['', 'Isaac − MuJoCo:', '']
for k, v in out['f'].items():
    d = v.get('isaac_minus_mujoco')
    if d:
        sep = '–' if d['separation_after_cut_start_s'] is None else f"{d['separation_after_cut_start_s']:+.2f} s"
        md.append(f"- {k}: both success {d['both_success']}; peak knife |F| {100 * d['peak_force_rel']:+.1f} %; separation after cut start {sep}; "
                  f"pad Fz mean during cut {d['pad_force_z_cut_mean_N']:+.3f} N; pad |F| peak {100 * d['peak_hold_force_rel']:+.1f} %")
(R / 'v2_ef_compare.json').write_text(json.dumps(out, indent=2, default=str) + '\n')
(R / 'v2_ef_compare.md').write_text('\n'.join(md) + '\n')
print('\n'.join(md))
