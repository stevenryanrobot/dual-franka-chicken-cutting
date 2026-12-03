# Isaac v2 (knife_6 + chicken breast): step halving (e) and MuJoCo comparison (f)

## e: Isaac step halving (gate 15 %, peak |F| over every physics step, no filtering)

| case | dt peak |F| (N) | dt/2 peak |F| (N) | rel diff | duration dt / dt/2 (s) | duration rel diff | separated both | same source | verdict |
|---|---|---|---|---|---|---|---|---|
| dual_arm_oracle 0.001->0.0005 | 2.676 | 2.804 | 4.8 % | 26.60 / 25.03 | 5.9 % | True | True | PASS |
| dual_arm_oracle 0.0005->0.00025 | 2.804 | 2.590 | 7.6 % | 25.03 / 25.10 | 0.3 % | True | True | PASS |
| single_knife 0.001->0.0005 | 2.633 | 2.564 | 2.6 % | – | – | True | True | PASS |
| single_knife 0.0005->0.00025 | 2.564 | 2.195 | 14.4 % | – | – | True | True | PASS |

MuJoCo reference dt 0.001 -> 0.0005: peak |F| 2.587 vs 2.590 N, rel diff 0.1 %.

MuJoCo reference dt 0.0005 -> 0.00025: peak |F| 2.590 vs 2.421 N, rel diff 6.5 %.

## f: Isaac vs MuJoCo, same config (fillet + knife6, seed 0)

| config | engine | success | sim end (s) | separated at (s) | sep. after cut start (s) | peak knife |F| (N) | knife |F| p95 cut (N) | pad Fz mean cut (N) | pad |F| peak (N) |
|---|---|---|---|---|---|---|---|---|---|
| oracle_dt0.001 | isaac | True | 26.60 | 19.97 | 9.31 | 2.676 | 1.792 | 1.001 | 1.192 |
| oracle_dt0.001 | mujoco | True | 54.90 | 26.04 | 15.38 | 2.587 | 2.019 | 1.006 | 2.113 |
| oracle_dt0.001 | source files identical (skills.py, vision.py, control.py, fillet_tissue.py, agent.py, tools.py, meatrender.py, scene.py, config.py): True  | | | | | | | | |
| oracle_dt0.0005 | isaac | True | 25.03 | 18.22 | 7.57 | 2.804 | 1.691 | 1.003 | 1.459 |
| oracle_dt0.0005 | mujoco | True | 30.42 | 24.24 | 13.58 | 2.590 | 2.124 | 1.007 | 2.102 |
| oracle_dt0.0005 | source files identical (skills.py, vision.py, control.py, fillet_tissue.py, agent.py, tools.py, meatrender.py, scene.py, config.py): True  | | | | | | | | |
| oracle_dt0.00025 | isaac | True | 25.10 | 18.29 | 7.64 | 2.590 | 1.606 | 1.005 | 1.783 |
| oracle_dt0.00025 | mujoco | True | 28.83 | 22.29 | 11.63 | 2.421 | 2.014 | 1.008 | 2.157 |
| oracle_dt0.00025 | source files identical (skills.py, vision.py, control.py, fillet_tissue.py, agent.py, tools.py, meatrender.py, scene.py, config.py): True  | | | | | | | | |
| rgbd_dt0.0005 | isaac | True | 49.67 | 18.18 | 7.62 | 3.099 | 1.568 | 1.005 | 4.567 |
| rgbd_dt0.0005 | mujoco | True | 31.40 | 21.47 | 10.91 | 2.602 | 2.092 | 0.998 | 2.972 |
| rgbd_dt0.0005 | source files identical (skills.py, vision.py, control.py, fillet_tissue.py, agent.py, tools.py, meatrender.py, scene.py, config.py): True  | | | | | | | | |

Isaac − MuJoCo:

- oracle_dt0.001: both success True; peak knife |F| +3.5 %; separation after cut start -6.07 s; pad Fz mean during cut -0.006 N; pad |F| peak -43.6 %
- oracle_dt0.0005: both success True; peak knife |F| +8.3 %; separation after cut start -6.01 s; pad Fz mean during cut -0.004 N; pad |F| peak -30.6 %
- oracle_dt0.00025: both success True; peak knife |F| +7.0 %; separation after cut start -3.99 s; pad Fz mean during cut -0.003 N; pad |F| peak -17.3 %
- rgbd_dt0.0005: both success True; peak knife |F| +19.1 %; separation after cut start -3.29 s; pad Fz mean during cut +0.007 N; pad |F| peak +53.7 %
