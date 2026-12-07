# Ablation G — summary (facts only; generated 2026-12-07 10:47:04 EST by scripts/v3_ablation_summary.py)

Groups: A = rule flow + fixed feed (calibrated, `evidence/v3/calibration/fixed_feed/fixed_feed.json`); B = rule flow + force-feedback admittance (= SM); C = GPT skill scheduling (gpt-6-astra) + same admittance (= AG). Scenes and seeds: `evidence/v4/PREREGISTRATION_r2.md` (G, round 2: scene k seeds 73010+100k … +9). Success = unified evaluator (oracle graph) and no method failure.

Mean contact force = mean right-wrist force norm over samples with knife-tissue contact (|material_force_z| > 0.05 N). Peak force: v2 step-convergence of the peak-force term failed (21.6 % > 15 %) — small peak differences are not evidence.

Round 2 (v4): n = valid trials (success denominator); API_ERROR trials, if any, are listed separately (prereg r2). Group C (GPT) runs only when OpenAI credit is available: cells without any C trial are "pending (API credit)". Budget rule DEVIATIONS_r2 R2-D2 (fixed before any round-2 GPT call): group C runs only the first 5 preregistered seeds per scene (73010+100k … +4) under a USD 20 cap; trials listed in evidence/v4/formal/AG_R2_NOT_RUN_BUDGET.md are "not run (budget)" — not failures, not in n.

Code commits: 8a8323fe470ca95a7e7e2c66f87b68a6f32296e1

| Group | Scene | n | API_ERROR (excl.) | Success | Wilson 95% | Overload ABORT | Other failures | Peak knife F median / max (N) | Mean contact F (N) | Sim time median (s) | Task time median (s) | GPT calls |
|---|---|---:|---:|---:|---|---:|---|---|---:|---:|---:|---:|
| A fixed feed (rule) | G_nominal | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 3.58 / 8.31 | 1.03 | 37.5 | 37.5 | – |
| A | G_resist_low | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 2.05 / 2.67 | 0.53 | 37.1 | 37.1 | – |
| A | G_resist_high | 10 | 0 | 3/10 | 0.11–0.60 | 7 | – | 12.04 / 12.12 | 2.54 | 26.8 | 26.8 | – |
| A | G_offset | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 3.88 / 10.75 | 1.24 | 37.3 | 37.3 | – |
| A | **all scenes** | 40 | 0 | 33/40 | 0.68–0.91 | 7 | – | 3.74 / 12.12 | 1.34 | 37.1 | 37.1 | – |
| B admittance (rule) = SM | G_nominal | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 2.55 / 2.67 | 1.38 | 31.7 | 31.7 | – |
| B | G_resist_low | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 2.33 / 2.59 | 0.99 | 29.0 | 29.0 | – |
| B | G_resist_high | 10 | 0 | 9/10 | 0.60–0.98 | 0 | UNSUPPORTED_SEAM_ORIENTATION ×1 | 2.63 / 3.41 | 1.80 | 43.8 | 43.8 | – |
| B | G_offset | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 2.53 / 2.72 | 1.50 | 33.9 | 33.9 | – |
| B | **all scenes** | 40 | 0 | 39/40 | 0.87–1.00 | 0 | UNSUPPORTED_SEAM_ORIENTATION ×1 | 2.51 / 3.41 | 1.42 | 32.5 | 32.5 | – |
| C admittance (GPT) = AG | G_nominal (5 run of 5 planned, R2-D2) | 5 | 0 | 5/5 | 0.57–1.00 | 0 | – | 2.58 / 2.67 | 1.41 | 31.6 | 43.2 | 35 |
| C | G_resist_low (5 run of 5 planned, R2-D2) | 5 | 0 | 5/5 | 0.57–1.00 | 0 | – | 2.26 / 2.51 | 1.06 | 29.7 | 41.6 | 35 |
| C | G_resist_high (4 run of 5 planned, R2-D2; +1 not run (budget)) | 4 | 0 | 4/4 | 0.51–1.00 | 0 | – | 2.60 / 2.65 | 1.80 | 39.7 | 52.2 | 28 |
| C | G_offset (4 run of 5 planned, R2-D2; +1 not run (budget)) | 4 | 0 | 4/4 | 0.51–1.00 | 0 | – | 2.56 / 2.72 | 1.32 | 32.1 | 44.7 | 28 |
| C | **all scenes** (18 run of 20 planned, R2-D2; +2 not run (budget)) | 18 | 0 | 18/18 | 0.82–1.00 | 0 | – | 2.56 / 2.72 | 1.38 | 31.7 | 43.3 | 126 |

Per-trial values: `summary.json` (cells.*.trials). Failed trials are all kept.

