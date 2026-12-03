# Step convergence (fillet + knife6, oracle, rule planner, force control)

From evidence/v2/acceptance_fillet/ACCEPTANCE.json (default dt 0.5 ms):

| dt | 1 ms | 0.5 ms (default) | 0.25 ms | 0.125 ms |
|---|---:|---:|---:|---:|
| peak wrist |F| (every physics step) | 2.587 N | 2.590 N | 2.421 N | 2.944 N |
| task duration | 54.9 s (slip -> recover -> re-cut) | 30.4 s | 28.8 s | 29.8 s |

Gates (15 %, unchanged): 0.5 vs 0.25 ms force 6.5 % PASS, duration 5.2 % PASS;
0.25 vs 0.125 ms force 21.6 % FAIL. Brief's 1/0.5/0.25 trio: force 0.1 % / 6.5 %
PASS, 1 ms duration +80 % FAIL (informational; 1 ms is coarser than the model's
stable step, see STATUS_v2).

The 0.125 ms peak (peak_probe_0.000125.json, every physics step around the
maximum): the MATERIAL force on the knife rises 1.7 -> 2.86 N for three
sub-steps (0.375 ms) and drops back - a link yielding/breaking transient that
0.25 ms does not resolve. Forces logged at the 100 Hz control rate converge
(max 2.39 N at 0.25 ms vs 2.48 N at 0.125 ms, 3.6 %). Not filtered; reported
as not converged.
