# Formal experiment (§13) — RGB-D, synthetic tissue, predefined seam

base config sha256 `3933cb038ed333a8`, code sha256 `15bf0d6ce76f4b47`

Targets: nominal >= 27/30; perturbed (recovery) >= 24/30; no non-finite state, no illegal tool call, no forbidden collision.

| group | split | success | vision_verified | mean peak |F| N | p95 Fz N (mean) | max lateral err mm | recoveries used | illegal tool calls | forbidden contacts |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A_fixed_rule | nominal | 30/30 | 30/30 | 2.36 | 1.02 | 1.02 | 0 | 0 | 0 |
| A_fixed_rule | perturbed | 5/30 | 5/30 | 1.78 | 0.77 | 13.02 | 0 | 0 | 0 |
| B_force_rule | nominal | 30/30 | 30/30 | 1.97 | 0.86 | 0.75 | 0 | 0 | 0 |
| B_force_rule | perturbed | 0/30 | 0/30 | 1.31 | 0.55 | 11.38 | 0 | 0 | 0 |
| C_force_rule_recover | nominal | 30/30 | 30/30 | 1.97 | 0.86 | 0.75 | 0 | 0 | 0 |
| C_force_rule_recover | perturbed | 23/30 | 23/30 | 2.06 | 0.65 | 11.38 | 23 | 0 | 0 |

| D_force_gpt | both | BLOCKED: OPENAI_API_KEY not configured; not run, not substituted |||||||||

## Failure breakdown

- A_fixed_rule/perturbed: LATERAL_DEVIATION x8 (seeds [300, 302, 314, 315, 317, 320, 323, 328]); OBSERVATION_UNCERTAIN x15 (seeds [301, 303, 305, 306, 308, 309, 311, 312, 318, 321, 322, 324, 325, 326, 329]); TISSUE_SLIP x2 (seeds [316, 327])
- B_force_rule/perturbed: TISSUE_SLIP x9 (seeds [300, 304, 307, 313, 314, 316, 317, 319, 327]); OBSERVATION_UNCERTAIN x15 (seeds [301, 303, 305, 306, 308, 309, 311, 312, 318, 321, 322, 324, 325, 326, 329]); LATERAL_DEVIATION x6 (seeds [302, 310, 315, 320, 323, 328])
- C_force_rule_recover/perturbed: RECOVER_FAILED x7 (seeds [302, 304, 307, 310, 316, 319, 320])
