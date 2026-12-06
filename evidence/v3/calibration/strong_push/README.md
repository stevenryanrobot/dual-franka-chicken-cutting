# Strong slip push — calibration (S2 class `slip_push_strong`, also used by C1/C2)

Scene calibration on development seeds only (no formal seed was run). Slip = simulator-truth displacement of the meat's
node mean along the push direction (world +y); it is a property of the scene, never a method input. The 12 mm
TISSUE_SLIP gate was **not** changed. Script: `scripts/v3_calib_strong_push.py`.

## Result (definition used in S2)
`dist_push_distance = 0.030 m`, `dist_push_duration = 0.3 s`, `dist_push_force = 8 N` (force cap), start
t0 ~ U[13,17] s (same draw as the weak push; the first cut is in progress for every seed).
It is a displacement-bounded "hand" push (`Simulation.hand_push`): a PD controller on the meat's node mean follows a
minimum-jerk 30 mm profile in +y for 0.3 s, total force capped at 8 N and distributed in proportion to node mass; no
force afterwards. The meat ends up less than 30 mm away because the pad and the knife hold it.

Full SM episodes, seeds 40200–40219 (`full_X30mm_T0.3/`, `summary_full_X30mm_T0.3.json`):

| | value |
|---|---|
| peak slip (node mean, +y, within 1.5 s of t0) | min 13.6, p25 16.5, **median 19.3**, p75 24.6, max 27.7 mm |
| > 12 mm gate | 20 / 20 |
| in the 15–25 mm target | 12 / 20 (4 at 25.9–27.7 mm, 4 at 13.6–14.9 mm; slip grows with an earlier push, i.e. a shallower knife) |
| fault raised during the cut, within 0.3 s of the push | 18 / 20: TISSUE_SLIP (6) or LATERAL_DEVIATION (12; the knife is in the kerf and the meat moves under it); both are recoverable faults. 40210 / 40211 (the two latest pushes, t0 16.4/16.5 s, peak 14.9/13.7 mm): no fault, the cut continued, verify reported not separated and SM re-cut (40210 released unverified, 40211 timed out) |
| SM ran `recover` | 19 / 20 (40211 only after a later fault at 74.8 s; 40210 never) |
| meat on the board / observable after the push | 10 / 10 in the grid (`grid/`), and every full episode re-observed successfully |
| SM success (only to confirm the scene works; not used to tune) | 16 / 20 (failures: TISSUE_SLIP after 2 recoveries, RECOVER_RETRACT_PATH_BLOCKED, RELEASED_UNVERIFIED, EPISODE_TIMEOUT) |

Grid (`grid/`, `summary_grid.json`; seeds 40200–40209; method stops at its first fault, scene observed 1.5 s):

| commanded | peak slip min / median / max (mm) | in 15–25 | on board |
|---|---|---|---|
| 20 mm / 0.3 s | 9.9 / 12.1 / 16.5 | 2/10 | 10/10 |
| 25 mm / 0.3 s | 12.9 / 15.8 / 21.4 | 6/10 | 10/10 |
| **30 mm / 0.3 s** | **15.4 / 19.7 / 27.1** | **8/10** | 10/10 |

## Why not a constant force
`SUPERSEDED_README.md`: constant-force pulses (3–10 N, 0.2–0.4 s) are bimodal. While the pad keeps contact the
meat slips 10–33 mm; when the pad loses contact only board friction (~1–1.5 N for a 0.15 kg fillet) resists and the
meat is flung 0.07–3.7 m off the board (already at 3 N / 0.2 s on 2 of 3 seeds, at 5 N on 2 of 5). No force/duration
gives a controlled 15–25 mm slip with the meat still on the board. Those grids are kept in `grid_superseded_*`.

## Weak push
`slip_push_weak` = the preview `slip_push` unchanged: constant 2.5 N for 0.2 s (identical overrides, checked on seeds
40000–40049).

## Code change outside cut_w1's file list (flagged to the 管家)
`Config.dist_push_distance` (default 0.0) and `Simulation.hand_push()`; with the default the push code path is
byte-identical. The new Config field changes every `config_sha256` (as `knife_contact_always` did in c4d4ca4).
