# DP variants, round 2 (v4, A6) — v4_w3

Selection rule: `evidence/v3/dp/SELECTION_RULE.md` (unchanged; validation rollout seeds 30500–30519, 20 scenes; candidates best + last).
The v3 candidates take part with their v3 validation results (validation code identical: `git diff 6249a4d 756abc8 -- src` is empty);
on equal validation successes the v3 pick is kept (v4 BRIEF). Script: `scripts/v4_dp_select.py`. Result: `SELECTED.md` / `SELECTED.json`.
Only standard Diffusion-Policy knobs (training length, more demonstrations, fine-tuning on more data); nothing privileged.

## Diagnosis first (DP-state)
`diag/DPSTATE_DIAGNOSIS.md`: normalisation correct; DP-state's cut-position errors come from the cut line not being observable
without a camera (the frame-0 observation carries no placement information; DP-state cuts at a fixed world position, slope −1.05,
r = −0.94; all 7 round-1 S1 position failures are scenes shifted > 6 mm). No variant can fix that without a sensor.

## Main baselines
### DP-image V2c — V2 trained to convergence
- Change: none to the model/data/schedule. The v3 V2 run was stopped by the 220-min time cap at 69k iterations while the validation
  denoising loss was still falling (GPU shared by three trainings then, ~310 it/min). V2c resumes the v3 `last.pt` (same optimizer,
  cosine schedule over 150k, RNG state) and continues until the convergence rule or the v4 time cap (cumulative 318 min).
- Why: "train until the validation loss converges" (standard practice; the v3 run was not converged).

### DP-state V3 — more demonstrations (planned; see results)
- Change: V0 configuration, trained from scratch on the 200 v3 demos + the v4 extra demos (SM, `train_overrides(seed)`, seeds 20213+
  in order, the frozen v3 recorder worktree `dfc_frozen_record`; contiguous completed seed prefix at the 01:15 cut-off, failures
  logged, never re-picked).
- Expected effect (stated before results): can only reduce "did not cut through" failures; the position error is set by the diagnosis.

## ADDITIONAL variant (does not replace a main baseline)
### DPimage P2 — "DP trained with perturbed demonstrations"
- Data: the 200 v3 demos + SM demos recorded in S2-class disturbed scenes, development seeds 25000+ (class of seed s =
  `S2_KINDS[(s-25000) % 8]`, `s2_overrides(kind, s)`), recorder = tag v3-prereg-r1 code (src identical to master; default SM path
  byte-identical to the frozen demo recorder), kept = SM COMPLETE and evaluator success; contiguous prefix at the 01:30 cut-off.
- Model: V2 configuration, **initialised from the selected v3 DP-image V2 best@69k** and fine-tuned (fresh AdamW, cosine over 40k,
  convergence rule with min 5k iterations — a deviation from the rule's "≥ 20 000 iterations" floor, which was written for training from scratch; P2 starts from a converged checkpoint. Applies only to the additional variant). Min–max normalisers = union of the v3 checkpoint's ranges and the new data's ranges (disturbed
  scenes, e.g. lateral_offset, leave the old ranges and must not be clipped). Training from scratch did not fit the night's time budget.
- Selected among its own candidates by the same validation rule (seeds 30500–30519, undisturbed scenes); no disturbed validation seeds.

## Results
(filled in below as runs finish; times from `date`)
