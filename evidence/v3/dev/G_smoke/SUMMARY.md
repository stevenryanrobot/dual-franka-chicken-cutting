# Ablation G — summary (facts only; generated 2026-12-05 21:59:38 EST by scripts/v3_ablation_summary.py)

Groups: A = rule flow + fixed feed (calibrated, `evidence/v3/calibration/fixed_feed/fixed_feed.json`); B = rule flow + force-feedback admittance (= SM); C = GPT skill scheduling (gpt-6.2-sol) + same admittance (= AG). Scenes and seeds: `evidence/v3/PREREGISTRATION.md` (G). Success = unified evaluator (oracle graph) and no method failure.

Mean contact force = mean right-wrist force norm over samples with knife-tissue contact (|material_force_z| > 0.05 N). Peak force: v2 step-convergence of the peak-force term failed (21.6 % > 15 %) — small peak differences are not evidence.

Code commits: e839183fc79823eb1c16884736e28759590bb3c5+dirty

| Group | Scene | n | Success | Wilson 95% | Overload ABORT | Other failures | Peak knife F median / max (N) | Mean contact F (N) | Sim time median (s) | Task time median (s) | GPT calls |
|---|---|---:|---:|---|---:|---|---|---:|---:|---:|---:|
| A fixed feed (rule) | G_nominal (in progress 1/10) | 1 | 1/1 | 0.21–1.00 | 0 | – | 4.96 / 4.96 | 1.21 | 38.6 | 38.6 | – |
| A | G_resist_low (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| A | G_resist_high (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| A | G_offset (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| A | **all scenes** | 1 | 1/1 | 0.21–1.00 | 0 | – | 4.96 / 4.96 | 1.21 | 38.6 | 38.6 | – |
| B admittance (rule) = SM | G_nominal (in progress 1/10) | 1 | 1/1 | 0.21–1.00 | 0 | – | 2.58 / 2.58 | 1.51 | 57.1 | 57.1 | – |
| B | G_resist_low (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| B | G_resist_high (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| B | G_offset (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| B | **all scenes** | 1 | 1/1 | 0.21–1.00 | 0 | – | 2.58 / 2.58 | 1.51 | 57.1 | 57.1 | – |
| C admittance (GPT) = AG | G_nominal (in progress 1/10) | 1 | 1/1 | 0.21–1.00 | 0 | – | 2.69 / 2.69 | 1.39 | 40.2 | 56.2 | 7 |
| C | G_resist_low (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| C | G_resist_high (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| C | G_offset (in progress 0/10) | 0 | 0/0 | – | 0 | – | – / – | – | – | – | – |
| C | **all scenes** | 1 | 1/1 | 0.21–1.00 | 0 | – | 2.69 / 2.69 | 1.39 | 40.2 | 56.2 | 7 |

Per-trial values: `summary.json` (cells.*.trials). Failed trials are all kept.

