# Isaac v2 (knife_6 + chicken breast): step halving (e) and MuJoCo comparison (f)

## e: Isaac step halving (gate 15 %, peak |F| over every physics step, no filtering)

| case | dt peak |F| (N) | dt/2 peak |F| (N) | rel diff | duration dt / dt/2 (s) | duration rel diff | separated both | same source | verdict |
|---|---|---|---|---|---|---|---|---|
| dual_arm_oracle 0.001->0.0005 | 2.390 | 2.586 | 8.2 % | 24.10 / 25.05 | 3.9 % | True | False | PASS |
| single_knife 0.001->0.0005 | 1.752 | 1.927 | 10.0 % | – | – | True | True | PASS |

MuJoCo reference dt 0.001 -> 0.0005: peak |F| 2.479 vs 2.444 N, rel diff 1.4 %.

## f: Isaac vs MuJoCo, same config (fillet + knife6, seed 0)

| config | engine | success | sim end (s) | separated at (s) | sep. after cut start (s) | peak knife |F| (N) | knife |F| p95 cut (N) | pad Fz mean cut (N) | pad |F| peak (N) |
|---|---|---|---|---|---|---|---|---|---|
| oracle_dt0.001 | isaac | True | 24.10 | 17.31 | 6.65 | 2.390 | 1.118 | 1.003 | 1.137 |
| oracle_dt0.001 | mujoco | True | 85.99 | 31.66 | 21.00 | 2.479 | 2.072 | 0.996 | 2.079 |
| oracle_dt0.001 | source files identical (skills.py, vision.py, control.py, fillet_tissue.py, agent.py, tools.py, meatrender.py, scene.py, config.py): False ['skills.py', 'fillet_tissue.py'] | | | | | | | | |
| oracle_dt0.0005 | isaac | True | 25.05 | 18.25 | 7.60 | 2.586 | 1.702 | 1.004 | 1.459 |
| oracle_dt0.0005 | mujoco | True | 32.25 | 25.91 | 15.25 | 2.444 | 2.173 | 1.006 | 2.102 |
| oracle_dt0.0005 | source files identical (skills.py, vision.py, control.py, fillet_tissue.py, agent.py, tools.py, meatrender.py, scene.py, config.py): False ['skills.py', 'fillet_tissue.py'] | | | | | | | | |
| rgbd_dt0.001 | isaac | NOT_RUN | | | | | | | |
| rgbd_dt0.001 | mujoco | False | 120.40 | – | – | 2.422 | 2.148 | 0.991 | 3.221 |

Isaac − MuJoCo:

- oracle_dt0.001: both success True; peak knife |F| -3.6 %; separation after cut start -14.35 s; pad Fz mean during cut +0.007 N; pad |F| peak -45.3 %
- oracle_dt0.0005: both success True; peak knife |F| +5.8 %; separation after cut start -7.65 s; pad Fz mean during cut -0.002 N; pad |F| peak -30.6 %
