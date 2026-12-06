# Ablation G — summary (facts only; generated 2026-12-06 03:02:06 EST by scripts/v3_ablation_summary.py)

Groups: A = rule flow + fixed feed (calibrated, `evidence/v3/calibration/fixed_feed/fixed_feed.json`); B = rule flow + force-feedback admittance (= SM); C = GPT skill scheduling (gpt-6-astra) + same admittance (= AG). Scenes and seeds: `evidence/v3/PREREGISTRATION.md` (G). Success = unified evaluator (oracle graph) and no method failure.

Mean contact force = mean right-wrist force norm over samples with knife-tissue contact (|material_force_z| > 0.05 N). Peak force: v2 step-convergence of the peak-force term failed (21.6 % > 15 %) — small peak differences are not evidence.

n = valid trials (success denominator). API_ERROR = trials whose GPT requests failed: the OpenAI account credit was exhausted from 02:21:45 EST (HTTP 429 insufficient_quota); per the boss DECISION of 02:40 they are kept and listed, not counted in n, and no further group-C trials were run. Cells with n < 10 are marked in progress / stopped.

Code commits: db58271f0c1dfce634770f7c29fbf710ebf23c41

| Group | Scene | n | API_ERROR (excl.) | Success | Wilson 95% | Overload ABORT | Other failures | Peak knife F median / max (N) | Mean contact F (N) | Sim time median (s) | Task time median (s) | GPT calls |
|---|---|---:|---:|---:|---|---:|---|---|---:|---:|---:|---:|
| A fixed feed (rule) | G_nominal | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 4.19 / 6.83 | 1.04 | 37.0 | 37.0 | – |
| A | G_resist_low | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 1.89 / 2.23 | 0.43 | 37.4 | 37.4 | – |
| A | G_resist_high | 10 | 0 | 6/10 | 0.31–0.83 | 4 | – | 9.25 / 12.06 | 2.41 | 36.7 | 36.7 | – |
| A | G_offset | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 4.42 / 6.79 | 1.27 | 37.7 | 37.7 | – |
| A | **all scenes** | 40 | 0 | 36/40 | 0.77–0.96 | 4 | – | 4.28 / 12.06 | 1.29 | 37.0 | 37.0 | – |
| B admittance (rule) = SM | G_nominal | 10 | 0 | 9/10 | 0.60–0.98 | 0 | RELEASED_UNVERIFIED ×1 | 2.51 / 2.70 | 1.34 | 33.9 | 33.9 | – |
| B | G_resist_low | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 2.35 / 2.48 | 0.90 | 29.4 | 29.4 | – |
| B | G_resist_high | 10 | 0 | 8/10 | 0.49–0.94 | 0 | EPISODE_TIMEOUT ×1, EVAL_FAILED_AFTER_METHOD_COMPLETE ×1 | 2.59 / 2.81 | 1.76 | 60.7 | 60.7 | – |
| B | G_offset | 10 | 0 | 10/10 | 0.72–1.00 | 0 | – | 2.54 / 2.64 | 1.50 | 35.2 | 35.2 | – |
| B | **all scenes** | 40 | 0 | 37/40 | 0.80–0.97 | 0 | RELEASED_UNVERIFIED ×1, EPISODE_TIMEOUT ×1, EVAL_FAILED_AFTER_METHOD_COMPLETE ×1 | 2.49 / 2.81 | 1.38 | 37.4 | 37.4 | – |
| C admittance (GPT) = AG | G_nominal (stopped: 2/10, GPT credit exhausted) | 2 | 2 | 1/2 | 0.09–0.91 | 0 | METHOD_ABORTED ×1 | 2.44 / 2.47 | 1.22 | 52.3 | 77.4 | 26 |
| C | G_resist_low (stopped: 2/10, GPT credit exhausted) | 2 | 2 | 2/2 | 0.34–1.00 | 0 | – | 2.26 / 2.39 | 0.94 | 39.4 | 57.3 | 20 |
| C | G_resist_high (stopped: 1/10, GPT credit exhausted) | 1 | 3 | 1/1 | 0.21–1.00 | 0 | – | 2.61 / 2.61 | 1.65 | 62.1 | 78.8 | 10 |
| C | G_offset (stopped: 1/10, GPT credit exhausted) | 1 | 3 | 1/1 | 0.21–1.00 | 0 | – | 2.63 / 2.63 | 1.49 | 34.9 | 47.2 | 7 |
| C | **all scenes** | 6 | 10 | 5/6 | 0.44–0.97 | 0 | METHOD_ABORTED ×1 | 2.44 / 2.63 | 1.24 | 42.7 | 61.0 | 63 |

Per-trial values: `summary.json` (cells.*.trials). Failed trials are all kept.

