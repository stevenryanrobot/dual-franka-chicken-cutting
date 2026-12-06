# S2 smoke check — SM (RulePlanner), development seeds only

Purpose: confirm each S2 class triggers as defined and the episode runs end to end. Class definitions were fixed in
`src/dualcut/v3/scenarios.py` (commit e839183 / strong push 734270b) **before** these runs and were not changed after
seeing them. One seed per class, plus a second seed for each combined class. Videos: `data_v3/dev/S2_*/`.

| class | seed | SM success | failure reason | faults raised (skill:detail) | recoveries | sim s |
|---|---|---|---|---|---|---|
| slip_push_weak | 40600 | yes | – | cut:TISSUE_SLIP ×2 | 2 | 81 |
| slip_push_strong | 40601 | yes | – | cut:LATERAL_DEVIATION | 1 | 53 |
| lens_occlusion | 40602 | yes | – | cut:OBSERVATION_UNCERTAIN | 1 | 53 |
| lateral_offset | 40603 | yes | – | – | 0 | 59 |
| shape_ood | 40604 | yes | – | cut:TISSUE_SLIP ×2 | 2 | 96 |
| stiffness_ood | 40605 | no | RELEASED_UNVERIFIED | – (3 passes, kerf never ≥ 2.5 mm; 1 extra strip) | 0 | 96 |
| push_occlusion_sync (C1) | 40606 | yes | – | cut:OBSERVATION_UNCERTAIN (recover needed 4 re-observe attempts, until the 10 s occlusion ended) | 1 | 55 |
| push_occlusion_sync (C1) | 40616 | yes | – | cut:OBSERVATION_UNCERTAIN | 1 | 57 |
| bump_after_cut (C2) | 40607 | no | RELEASED_UNVERIFIED | – (push at 29.3 s, during verify) | 0 | 113 |
| bump_after_cut (C2) | 40617 | no | RELEASED_UNVERIFIED | – (push at 27.0 s, during verify) | 0 | 75 |

Observations (descriptive only; nothing was tuned on them):
- C1: the push lands while the camera is occluded, so no slip check can fire; SM's `cut` fails on
  OBSERVATION_UNCERTAIN, and `recover` re-observes until the occlusion ends. In both seeds SM then re-aligned on the
  meat's new position and succeeded.
- C2: on both seeds the push arrived while `verify` was dragging the support side. The pushed meat moved 53–56 mm with
  the pad ("free half followed"), so verify reported "not separated"; SM then re-cut along the executed line, which no
  longer matched the moved meat (kerf 0.3 mm on later probes), and released unverified with 3 / 2 pieces.
- stiffness_ood (soft meat, fl_k 12.1): the cut ran 28 s and later probes showed no open kerf ≥ 2.5 mm.
