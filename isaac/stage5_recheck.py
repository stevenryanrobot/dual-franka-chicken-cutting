"""Re-evaluate the stage-5 hold-force check from each run's CSV (project venv).
The first version averaged the last 1 s of 'stabilize', i.e. the admittance
ramp; the check now uses the cut phase mean (|err|<0.1 N) and the final
stabilize sample (|err|<0.25 N).  Old value kept under 'superseded_checks'."""
import csv, json
from pathlib import Path
R = Path(__file__).resolve().parent / 'results'
for j in sorted(R.glob('stage5_*.json')):
    c = j.with_suffix('.csv')
    if not c.exists(): continue
    d = json.loads(j.read_text()); rows = list(csv.DictReader(c.open()))
    hold = d['provenance']['config']['hold_force']
    first_cut = next((i for i, r in enumerate(rows) if r['phase'] == 'cut'), len(rows))
    stab = [r for r in rows[:first_cut] if r['phase'] == 'stabilize']; cut = [r for r in rows if r['phase'] == 'cut']
    if not stab or not cut or 'checks' not in d or 'hold_force_closed_loop_near_target' not in d['checks']: continue
    end = float(stab[-1]['hold_force_z']); mc = sum(float(r['hold_force_z']) for r in cut) / len(cut)
    new = abs(mc - hold) < .1 and abs(end - hold) < .25
    if 'superseded_checks' not in d:
        d['superseded_checks'] = {'hold_force_closed_loop_near_target(last1s_of_stabilize<0.25N)': d['checks']['hold_force_closed_loop_near_target']}
    d['hold_force_z_end_of_stabilize_N'] = end; d['hold_force_z_during_cut_mean_N'] = mc
    d['checks']['hold_force_closed_loop_near_target'] = new
    if 'error' not in d: d['status'] = 'PASS' if all(d['checks'].values()) else 'FAIL'
    j.write_text(json.dumps(d, indent=2, ensure_ascii=False) + '\n'); print(j.name, d['status'], round(end, 3), round(mc, 4))
