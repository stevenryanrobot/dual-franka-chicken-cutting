# DP selection, round 2 (v4) — mechanical application of evidence/v3/dp/SELECTION_RULE.md (scripts/v4_dp_select.py)

Generated 2026-12-07 02:56 EST. Validation rollouts: seeds 30500–30519 (20 scenes), candidates best + last. v3 candidates take part with their v3 validation results (identical code). On equal validation successes the v3 candidate is kept (v4 BRIEF).

## DPstate: SELECTED DPstate_V0 best @ 55000 (v3; validation 17/20, val denoising loss 0.001253)
- checkpoint: `/home/steven/Documents/chicken_cutting/data_v3/dp/full/DPstate_V0/best.pt`
- sha256: `2f8dc90d86d5ffdecb7eae4b3474d1aafa3fb15a6794e4b681472076fccbd1e1`

| rank | run | round | candidate | iter | val successes /20 | val denoise loss |
|---:|---|---|---|---:|---:|---:|
| 1 | DPstate_V0 | v3 | best | 55000 | 17 | 0.001253 |
| 2 | DPstate_V0 | v3 | last | 65000 | 16 | 0.001297 |
| 3 | DPstate_V3 | v4 | best | 61000 | 16 | 0.001191 |
| 4 | DPstate_V3 | v4 | last | 71000 | 11 | 0.001204 |
| 5 | DPstate_V1 | v3 | last | 65000 | 10 | 0.001349 |
| 6 | DPstate_V1 | v3 | best | 55000 | 7 | 0.001338 |

## DPimage: SELECTED DPimage_V2c best @ 116000 (v4; validation 20/20, val denoising loss 0.001154)
- checkpoint: `/home/steven/Documents/chicken_cutting/data_v4/dp/full/DPimage_V2c/best.pt`
- sha256: `ca86f56cf294cf3cff3d6a06f74a1862dd694826af630bac9d1acb891eb37da4`

| rank | run | round | candidate | iter | val successes /20 | val denoise loss |
|---:|---|---|---|---:|---:|---:|
| 1 | DPimage_V2c | v4 | best | 116000 | 20 | 0.001154 |
| 2 | DPimage_V2c | v4 | last | 126000 | 20 | 0.001192 |
| 3 | DPimage_V2 | v3 | best | 69000 | 18 | 0.001463 |
| 4 | DPimage_V0 | v3 | last | 72000 | 5 | 0.001581 |
| 5 | DPimage_V0 | v3 | best | 71000 | 2 | 0.001586 |

## ADDITIONAL variant (does not replace a main baseline) DPimage_P2: last @ 40000 (validation 19/20)
- checkpoint: `/home/steven/Documents/chicken_cutting/data_v4/dp/full/DPimage_P2/final.pt`
- sha256: `714e0ac4d6d3818b287520735d6ffa72e3b029931bf0ec38c1b0b6dd40989042` (SELECTED.json key `DPimage_pert`)

- last @ 40000: 19/20, loss 0.000935
- best @ 36000: 19/20, loss 0.000938

