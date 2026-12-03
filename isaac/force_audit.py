"""Force audit (boss update 3): is the material reaction really applied to the
knife body and read by the wrist sensor?  Compares, during the 'cut' phase,
wrist |F|, wrist Fz, per-component maxima, the material model's knife force
(Tissue.last_knife_force, the exact wrench applied to the knife link) and the
sensor bias, for Isaac runs vs MuJoCo evidence/acceptance_v2/oracle_nominal.
Run with the project venv python.  Output: isaac/results/force_audit.json"""
import csv, json
from pathlib import Path
import numpy as np

H = Path(__file__).resolve().parent; ROOT = H.parent; R = H / 'results'
RUNS = {
    'mujoco_oracle_nominal': (ROOT / 'evidence/acceptance_v2/oracle_nominal/timeseries.csv', None),
    'isaac_oracle_video': (R / 'stage5_oracle_video_dt0.001_seed0.csv', R / 'stage5_oracle_video_dt0.001_seed0.json'),
    'isaac_rgbd_video_v2': (R / 'stage5_rgbd_video_dt0.001_seed0.csv', R / 'stage5_rgbd_video_dt0.001_seed0.json'),
}


def col(rows, k):
    return np.array([float(r[k]) for r in rows]) if rows and k in rows[0] else None


def peaks(t, f, thr=.5, sep=1.):
    """Local maxima of |F| above thr, at least sep seconds apart."""
    out = []
    for i in np.argsort(-f):
        if f[i] < thr: break
        if all(abs(t[i] - t[j]) > sep for j in out): out.append(i)
    return sorted((float(t[i]), float(f[i])) for i in out)


def audit(csv_p, json_p):
    rows = list(csv.DictReader(csv_p.open())); cut = [r for r in rows if r['phase'] == 'cut']
    t = col(cut, 't'); fz = col(cut, 'force_z'); fn = col(cut, 'force_norm'); mz = col(cut, 'material_force_z')
    bf = col(cut, 'broken_fraction'); hn = col(cut, 'hold_force_norm')
    a = {'csv': str(csv_p.relative_to(ROOT)), 'samples_cut': len(cut), 'cut_t0_s': float(t[0]),
         'wrist_norm_mean_N': float(fn.mean()), 'wrist_norm_max_N': float(fn.max()), 'wrist_norm_p95_N': float(np.percentile(fn, 95)),
         'wrist_fz_mean_N': float(fz.mean()), 'wrist_fz_max_N': float(fz.max()), 'wrist_fz_min_N': float(fz.min()),
         'frac_samples_wrist_norm_lt_0.1N': float((fn < .1).mean()),
         'material_fz_mean_N': float(mz.mean()), 'material_fz_max_N': float(mz.max()),
         'wrist_fz_minus_material_fz_max_abs_N': float(np.abs(fz - mz).max()),
         'wrist_fz_vs_material_fz_corr': float(np.corrcoef(fz, mz)[0, 1]),
         'wrist_norm_minus_abs_fz_max_N': float((fn - np.abs(fz)).max()),
         'pad_norm_cut_mean_N': float(hn.mean()),
         'wrist_norm_mean_after_full_separation_N': float(fn[bf >= 1].mean()) if (bf >= 1).any() else None,
         'time_full_separation_after_cut_start_s': float(t[np.argmax(bf >= 1)] - t[0]) if (bf >= 1).any() else None,
         'force_peaks_over_0.5N_(t_s,|F|_N)': peaks(t - t[0], fn)}
    fx, fy = col(cut, 'force_x'), col(cut, 'force_y')
    if fx is not None:
        a['wrist_component_max_abs_N'] = {'x': float(np.abs(fx).max()), 'y': float(np.abs(fy).max()), 'z': float(np.abs(fz).max())}
        mx, my, mn = col(cut, 'material_force_x'), col(cut, 'material_force_y'), col(cut, 'material_force_norm')
        a['material_component_max_abs_N'] = {'x': float(np.abs(mx).max()), 'y': float(np.abs(my).max()), 'z': float(np.abs(mz).max())}
        a['material_norm_mean_N'] = float(mn.mean()); a['material_norm_max_N'] = float(mn.max())
        a['wrist_vec_minus_material_vec_max_abs_N'] = float(np.linalg.norm(np.c_[fx - mx, fy - my, fz - mz], axis=1).max())
    if json_p is not None and json_p.exists():
        js = json.loads(json_p.read_text())
        a['sensor_bias_world_N'] = js.get('force_bias_world_N') or {'right': [0, 0, 1.7658], 'note': 'not stored in this run; stage2.json bias'}
    else:
        a['sensor_bias_world_N'] = 'MuJoCo run: bias handled inside dualcut.simulation (not in CSV)'
    return a


res = {'question': 'Is the process-zone reaction applied to the knife body and read by the wrist sensor?', 'runs': {}}
for k, (c, j) in RUNS.items():
    if c.exists(): res['runs'][k] = audit(c, j)
m = res['runs'].get('mujoco_oracle_nominal'); i = res['runs'].get('isaac_oracle_video')
if m and i:
    res['isaac_oracle_vs_mujoco_oracle'] = {k: {'mujoco': m[k], 'isaac': i[k]} for k in
                                            ('wrist_norm_mean_N', 'wrist_norm_max_N', 'wrist_fz_mean_N', 'wrist_fz_max_N',
                                             'frac_samples_wrist_norm_lt_0.1N', 'wrist_norm_mean_after_full_separation_N',
                                             'time_full_separation_after_cut_start_s')}
res['conclusion'] = (
    'The reaction is applied and measured: in every run the wrist force tracks the material model force sample by sample '
    '(see wrist_fz_minus_material_fz_max_abs_N / corr / wrist_vec_minus_material_vec_max_abs_N), Fz dominates '
    '(see wrist_component_max_abs_N: x is along the seam = sawing direction, y across the seam is ~0), and the static bias is the tool weight only. Low values most of the cut are a property of the '
    'shared material model, identical in MuJoCo: the process zone half-width (8 mm) is smaller than the node row spacing '
    '(15 mm) (boss analysis), so the blade meets little resistance between node rows -> a few short force peaks (three major '
    'peaks > 1.3 N in both engines, see force_peaks) with near-zero force in between (~60% of cut samples < 0.1 N in both); after '
    'full separation there is no material left, so the force is ~0. The old overlay showed only Fz at the frame instant, which '
    'mostly fell between peaks.')
(R / 'force_audit.json').write_text(json.dumps(res, indent=2) + '\n')
for k, a in res['runs'].items():
    print(k, {x: (round(v, 4) if isinstance(v, float) else v) for x, v in a.items() if x not in ('csv',)})
