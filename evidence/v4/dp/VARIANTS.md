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

| model | variant | stop | iterations | candidates (iter: val denoise loss) | validation successes /20 | status |
|---|---|---|---:|---|---|---|
| DP-image | V2 (v3) | time_cap | 69 000 | best 69k: 0.001463 | best 18/20 | v3 pick; candidate |
| DP-image | **V2c** (v4) | **converged** | 126 000 (289.8 min cumulative) | best 116k: 0.001154; last 126k: 0.001192 | **best 20/20**; last 20/20 | **SELECTED (best@116k)** |
| DP-state | V0 (v3) | converged | 65 000 | best 55k: 0.001253; last 65k: 0.001297 | best 17/20; last 16/20 | **SELECTED (kept, best@55k)** |
| DP-state | V3 (v4, 217 demos) | converged | 71 000 (69.1 min) | best 61k: 0.001191; last 71k: 0.001204 | best 16/20; last 11/20 | not better → v3 pick kept |

- V2c: the v3 DP-image was clearly under-trained — the validation denoising loss fell another 21 % after the 69k time cap and both
  V2c candidates succeed on all 20 validation scenes.
- V3 (+17 demos, +8.5 %): lower denoising loss but not more validation successes (best 16/20 vs 17/20). Failures (all ended by the end flag, no
  watchdog): best@61k = 3 cut-position errors (8.5, 9.7, 10.8 mm) + 1 not cut through (1 piece); last@71k = 8 cut-position errors
  (8.6–11.8 mm) + 1 not cut through. Consistent with the diagnosis: most remaining DP-state failures are cut-position errors that more
  demos cannot remove. Per the rule the v3 DP-state is kept.
- Selection written 2026-12-07 02:44 (`SELECTED.md`, sha256 there). Figures: `train_curves_v4_en.png`, `val_rollouts_v4_en.png`.
| DP-image | **P2** (v4 ADDITIONAL; 200 + 34 perturbed demos, fine-tuned from v3 V2 best@69k) | planned_iters_reached (40k; not converged by the rule) | 40 000 (≈70 min) | best 36k: 0.000938; last 40k: 0.000935 (other normaliser — not comparable to the main runs) | best 19/20; last 19/20 | **ADDITIONAL `DPimage_pert` = last@40k** (tie → lower loss) |

- P2 selected 02:57 among its own candidates only; it does not replace the main DP-image baseline (V2c best@116k).
