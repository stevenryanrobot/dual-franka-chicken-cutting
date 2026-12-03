# Experiment report

Synthetic tet-link chicken-breast model (path A, parameters not calibrated); no predefined cut plane: fracture only where the blade sweeps. See per-run verification mode.

| Planner | Controller | Vision | Trials | Successes | Success rate | Mean peak absolute Fz (N) |
|---|---|---|---:|---:|---:|---:|
| rule | fixed | oracle | 1 | 1 | 100.0% | 2.88 |
| rule | force | oracle | 6 | 6 | 100.0% | 2.53 |
| rule | force | rgbd | 6 | 6 | 100.0% | 2.64 |

## Failed trials


## Acceptance gates

Overall acceptance: NOT PASSED
- Failed gate: time_step_duration_convergence
- Failed gate: time_step_force_convergence_quarter
