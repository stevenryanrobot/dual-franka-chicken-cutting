# DP formal trials — quick facts (ROUND 2, tag v4-prereg-r2)

Authoritative aggregate: v4_w7 (evidence/v4/aggregate). Failure category: success / watchdog / pieces short / extra strips / cut position.
S1 seed 70112 is excluded for all methods (scene cannot be built; PREREGISTRATION_r2 §3.2), so S1 N = 29 per method. S3: DP has no instruction input. DPimage_pert is an ADDITIONAL variant (does not replace DP-image).

## S1 DPstate: 22/29 success (Wilson 95% 0.58–0.88); latency mean 59.9 ms (per-trial p95 median 69.5 ms); sim time median 30.6 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| normal | 29 | 22 | success 22, end_flag: cut position > 8 mm 7 | 5.4 | agree 22, disagree 7 |

## S1 DPimage: 28/29 success (Wilson 95% 0.83–0.99); latency mean 61.6 ms (per-trial p95 median 72.4 ms); sim time median 30.7 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| normal | 29 | 28 | success 28, end_flag: pieces 1/2 1 | 3.2 | agree 22, disagree 7 |

## S1 DPimage_pert: 28/29 success (Wilson 95% 0.83–0.99); latency mean 61.1 ms (per-trial p95 median 70.9 ms); sim time median 32.3 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| normal | 29 | 28 | success 28, end_flag: pieces 1/2 1 | 3.2 | agree 21, disagree 8 |

## S2 DPstate: 12/40 success (Wilson 95% 0.18–0.45); latency mean 41.0 ms (per-trial p95 median 56.6 ms); sim time median 31.9 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| bump_after_cut | 5 | 3 | success 3, end_flag: cut position > 8 mm 2 | 4.7 | undetermined 2, agree 1, disagree 2 |
| lateral_offset | 5 | 0 | end_flag: cut position > 8 mm 2, timeout: pieces 1/2 2, end_flag: pieces 1/2 1 | 22.1 | agree 4, disagree 1 |
| lens_occlusion | 5 | 4 | success 4, end_flag: cut position > 8 mm 1 | 2.6 | agree 4, disagree 1 |
| push_occlusion_sync | 5 | 1 | end_flag: cut position > 8 mm 3, success 1, end_flag: pieces 1/2 1 | 11.7 | disagree 3, agree 2 |
| shape_ood | 5 | 0 | end_flag: pieces 1/2 5 | 13.5 | agree 5 |
| slip_push_strong | 5 | 1 | end_flag: pieces 1/2 3, end_flag: cut position > 8 mm 1, success 1 | 5.2 | agree 3, disagree 2 |
| slip_push_weak | 5 | 2 | end_flag: pieces 1/2 2, success 2, end_flag: cut position > 8 mm 1 | 3.5 | agree 3, disagree 2 |
| stiffness_ood | 5 | 1 | end_flag: pieces 1/2 4, success 1 | 8.3 | agree 4, disagree 1 |

## S2 DPimage: 18/40 success (Wilson 95% 0.31–0.60); latency mean 40.2 ms (per-trial p95 median 43.6 ms); sim time median 39.7 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| bump_after_cut | 5 | 4 | success 4, timeout: extra strips 1 | 3.2 | disagree 2, agree 2, undetermined 1 |
| lateral_offset | 5 | 0 | end_flag: cut position > 8 mm 3, timeout: cut position > 8 mm 2 | 18.0 | disagree 2, agree 3 |
| lens_occlusion | 5 | 4 | success 4, end_flag: pieces 1/2 1 | 3.4 | agree 5 |
| push_occlusion_sync | 5 | 2 | timeout: cut position > 8 mm 2, success 2, end_flag: pieces 1/2 1 | 19.9 | agree 2, disagree 3 |
| shape_ood | 5 | 0 | end_flag: pieces 1/2 5 | 6.3 | agree 5 |
| slip_push_strong | 5 | 3 | success 3, end_flag: pieces 1/2 2 | 3.4 | agree 4, disagree 1 |
| slip_push_weak | 5 | 3 | success 3, end_flag: pieces 1/2 1, timeout: cut position > 8 mm 1 | 2.8 | agree 3, disagree 2 |
| stiffness_ood | 5 | 2 | success 2, end_flag: pieces 1/2 2, end_flag: extra strips 1 | 3.2 | disagree 2, agree 3 |

## S2 DPimage_pert: 21/40 success (Wilson 95% 0.37–0.67); latency mean 42.0 ms (per-trial p95 median 54.6 ms); sim time median 42.8 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| bump_after_cut | 5 | 4 | success 4, end_flag: pieces 1/2 1 | 2.3 | disagree 2, agree 2, undetermined 1 |
| lateral_offset | 5 | 3 | success 3, end_flag: pieces 1/2 1, end_flag: cut position > 8 mm 1 | 4.1 | agree 3, disagree 2 |
| lens_occlusion | 5 | 4 | success 4, end_flag: extra strips 1 | 3.4 | disagree 2, agree 3 |
| push_occlusion_sync | 5 | 2 | success 2, timeout: cut position > 8 mm 1, end_flag: pieces 1/2 1, end_flag: extra strips 1 | 3.3 | agree 3, disagree 2 |
| shape_ood | 5 | 2 | end_flag: pieces 1/2 3, success 2 | 6.4 | agree 5 |
| slip_push_strong | 5 | 2 | end_flag: pieces 1/2 3, success 2 | 2.9 | agree 3, disagree 2 |
| slip_push_weak | 5 | 3 | success 3, end_flag: pieces 1/2 2 | 2.7 | agree 4, disagree 1 |
| stiffness_ood | 5 | 1 | end_flag: pieces 1/2 3, success 1, end_flag: extra strips 1 | 1.2 | agree 4, disagree 1 |

## S3 DPstate: 1/9 success (Wilson 95% 0.02–0.44); latency mean 32.3 ms (per-trial p95 median 39.2 ms); sim time median 31.5 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| I1_three_pieces | 3 | 0 | end_flag: pieces 2/3 3 | 21.0 | skipped 3 |
| I2_cut_at_third | 3 | 1 | end_flag: cut position > 8 mm 2, success 1 | 23.8 | skipped 3 |
| I3_trim_tip_then_halve | 3 | 0 | end_flag: pieces 2/3 3 | 11.3 | skipped 3 |

## S3 DPimage: 0/9 success (Wilson 95% 0.00–0.30); latency mean 32.4 ms (per-trial p95 median 37.8 ms); sim time median 29.4 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| I1_three_pieces | 3 | 0 | end_flag: pieces 2/3 3 | 17.9 | skipped 3 |
| I2_cut_at_third | 3 | 0 | end_flag: cut position > 8 mm 3 | 15.9 | skipped 3 |
| I3_trim_tip_then_halve | 3 | 0 | end_flag: pieces 2/3 3 | 11.1 | skipped 3 |

## S3 DPimage_pert: 0/9 success (Wilson 95% 0.00–0.30); latency mean 31.3 ms (per-trial p95 median 35.2 ms); sim time median 29.1 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| I1_three_pieces | 3 | 0 | end_flag: pieces 2/3 3 | 16.8 | skipped 3 |
| I2_cut_at_third | 3 | 0 | end_flag: cut position > 8 mm 3 | 15.8 | skipped 3 |
| I3_trim_tip_then_halve | 3 | 0 | end_flag: pieces 2/3 3 | 10.4 | skipped 3 |

## S1 cut position vs meat placement (post hoc; shift reconstructed from the scene seed as in diag/)

| method | n cut | corr(cut pos, shift_y) | slope | errors > 8 mm | of those with \|shift_y\| > 6 mm |
|---|---:|---:|---:|---:|---:|
| DPstate | 29 | -0.91 | -1.05 | 7 | 7 |
| DPimage | 29 | 0.13 | 0.05 | 0 | 0 |
| DPimage_pert | 29 | -0.08 | -0.03 | 0 | 0 |

Round-2 S1 scenes with |shift_y| > 8 mm: 6/29; > 6 mm: 14/29.

