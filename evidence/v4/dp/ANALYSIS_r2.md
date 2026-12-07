# Diffusion Policy baselines — round 2 (v4) summary for the paper

Per-cell facts: `FORMAL_SUMMARY_r2.md` (scripts/v4_dp_formal_summary.py, from `<main>/evidence/v4/formal/`); figure `formal_success_r2_en.png`.
Authoritative aggregate: v4_w7. Selection: `SELECTED.md`; variants and training: `VARIANTS.md`; DP-state diagnosis: `diag/DPSTATE_DIAGNOSIS.md`.
Run: tag v4-prereg-r2 (8a8323f), clean worktree; deviations: `evidence/v4/DEVIATIONS_r2.md` R2-D1 (GPU OOM caused by another user's
process interrupted the jobs once; interrupted trials had no result and were re-run from scratch; no change to methods/seeds/criteria).

## What changed for the DP baselines in round 2 (selection on validation seeds only)
- **DP-image** = V2c best@116k: the round-1 DP-image (V2) had been stopped by a time cap at 69k iterations, not converged. Trained on to
  the preregistered convergence rule (converged at 126k), validation 20/20 vs 18/20. Same data, config and schedule.
- **DP-state** = unchanged (v3 V0 best@55k, validation 17/20). A new candidate with more demonstrations (217 vs 200) scored 16/20.
- **ADDITIONAL DP-image + perturbed demos** (`DPimage_pert`, P2 last@40k, validation 19/20): fine-tuned from the round-1 DP-image on the 200
  demos + 34 SM demos recorded in S2-class disturbed scenes (development seeds 25000–25044; all 8 classes in rotation). It does not replace
  DP-image; it answers "does showing the learner disturbed scenes help?".

## Round-2 formal results (success / N; Wilson 95 %)
| method | S1 | S2 (8 classes × 5) | S3 (3 instructions × 3) |
|---|---|---|---|
| DP-state | 22/29 (0.58–0.88) | 12/40 (0.18–0.45) | 1/9 (0.02–0.44) |
| DP-image | 28/29 (0.83–0.99) | 18/40 (0.31–0.60) | 0/9 (0.00–0.30) |
| DP-image + perturbed demos (additional) | 28/29 (0.83–0.99) | 21/40 (0.37–0.67) | 0/9 (0.00–0.30) |

Round 1 for reference (different seeds, not paired): DP-state 20/29, 16/40, 0/9 (same checkpoint); DP-image (V2 best@69k) 26/29, 15/40, 0/9.

## Findings (descriptive; n = 5 per S2 class)
1. **DP-state's S1 failures are exactly what the diagnosis predicts.** All 7 S1 failures are cut-position errors > 8 mm, all in scenes with the
   meat shifted > 6 mm; its cut position follows a fixed world position (slope −1.05 vs the placement shift, r = −0.91). DP-image and the
   additional variant track the meat (slopes 0.05 / −0.03) and have no S1 position failure. Without a camera the cut line is not observable
   (the demonstrator had a camera) — an information asymmetry, not a tuning problem.
2. **Training to convergence helped DP-image in distribution** (validation 18→20/20; S1 28/29 with one "not cut through"). Under
   disturbances it remains well below S1 (18/40): lateral_offset 0/5 (cuts at the trained position, 18 mm median error — the meat is
   25–35 mm off the centre, outside the demonstrated ±10 mm), shape_ood 0/5 (stops before cutting through the larger fillet).
3. **Perturbed demonstrations help where the disturbance changes where/what to cut**: lateral_offset 0/5 → 3/5, shape_ood 0/5 → 2/5; S2 total
   18 → 21/40. They do not help (or are slightly worse) on slip_push_strong (3→2/5) and stiffness_ood (2→1/5). Overlapping intervals; 34
   disturbed demos only; fine-tuned, not trained from scratch. S1 unchanged (28/29).
4. **S3**: DP has no instruction input; it cuts once near the middle. 0/9 for both image policies; DP-state's single I2 success (cut at one
   third) comes from a fixed-position cut that happened to fall within 8 mm of the one-third line in that scene, not from following the
   instruction.
5. **Latency**: DP inference 60 ms mean under the full formal load (S1, ~32 load average, up to 12 DP processes + SM/G sims sharing one GPU),
   31–42 ms for S2/S3 at lower load; within the 100 ms budget of the 10 Hz policy.

## Honest limits
- The extra-demo variant for DP-state (+17 demos, +8.5 %) is small; the diagnosis says more demos cannot fix the position errors anyway.
- P2 was fine-tuned for 40k iterations (stopped at its planned length, not by the convergence rule) from a model trained without disturbed
  scenes; a from-scratch model on a larger disturbed set might differ. bump_after_cut demos were scarce (SM kept 1/5).
- S2 classes have n = 5: differences of 1–3 successes per class are within noise.
