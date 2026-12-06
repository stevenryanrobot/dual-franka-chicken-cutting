# DP formal trials — quick facts (round 1, PREREGISTRATION v3-prereg-r1)

Authoritative aggregate: `evidence/v3/aggregate/` (cut_w3). Failure category: success / watchdog / pieces short / extra strips / cut position.
S1 seed 70007 is excluded for all methods (scene cannot be built; DEVIATIONS D3), so S1 N = 29 per method. S3: DP has no instruction input (unchanged policy, Chinese goal not consumed).

## S1 DPstate: 20/29 success (Wilson 95% 0.51–0.83); latency mean 29.0 ms (per-trial p95 median 33.8 ms); sim time median 31.9 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| normal | 29 | 20 | success 20, end_flag: cut position > 8 mm 7, end_flag: pieces 1/2 2 | 5.7 | disagree 22, agree 7 |

## S1 DPimage: 26/29 success (Wilson 95% 0.74–0.96); latency mean 30.6 ms (per-trial p95 median 35.8 ms); sim time median 31.8 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| normal | 29 | 26 | success 26, end_flag: pieces 1/2 2, end_flag: cut position > 8 mm 1 | 3.3 | disagree 17, agree 12 |

## S2 DPstate: 16/40 success (Wilson 95% 0.26–0.55); latency mean 28.3 ms (per-trial p95 median 32.2 ms); sim time median 29.9 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| bump_after_cut | 5 | 5 | success 5 | 3.8 | undetermined 3, disagree 1, agree 1 |
| lateral_offset | 5 | 0 | end_flag: pieces 1/2 4, end_flag: cut position > 8 mm 1 | 32.6 | disagree 1, agree 4 |
| lens_occlusion | 5 | 5 | success 5 | 4.2 | disagree 3, agree 2 |
| push_occlusion_sync | 5 | 1 | end_flag: pieces 1/2 4, success 1 | 3.7 | agree 4, disagree 1 |
| shape_ood | 5 | 0 | end_flag: pieces 1/2 5 | 5.5 | agree 5 |
| slip_push_strong | 5 | 1 | end_flag: pieces 1/2 3, end_flag: cut position > 8 mm 1, success 1 | 4.6 | disagree 2, agree 3 |
| slip_push_weak | 5 | 3 | success 3, end_flag: pieces 1/2 2 | 2.3 | disagree 3, agree 2 |
| stiffness_ood | 5 | 1 | end_flag: pieces 1/2 3, end_flag: cut position > 8 mm 1, success 1 | 3.5 | disagree 1, agree 4 |

## S2 DPimage: 15/40 success (Wilson 95% 0.24–0.53); latency mean 30.3 ms (per-trial p95 median 35.7 ms); sim time median 37.1 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| bump_after_cut | 5 | 4 | success 4, end_flag: pieces 1/2 1 | 3.4 | undetermined 2, agree 1, disagree 2 |
| lateral_offset | 5 | 1 | end_flag: pieces 1/2 3, success 1, end_flag: cut position > 8 mm 1 | 17.4 | disagree 2, agree 3 |
| lens_occlusion | 5 | 4 | success 4, end_flag: cut position > 8 mm 1 | 3.8 | agree 4, disagree 1 |
| push_occlusion_sync | 5 | 0 | timeout: cut position > 8 mm 2, end_flag: cut position > 8 mm 2, end_flag: pieces 1/2 1 | 12.8 | disagree 3, agree 2 |
| shape_ood | 5 | 0 | end_flag: pieces 1/2 5 | 0.3 | agree 5 |
| slip_push_strong | 5 | 1 | end_flag: pieces 1/2 3, end_flag: cut position > 8 mm 1, success 1 | 10.7 | disagree 2, agree 3 |
| slip_push_weak | 5 | 1 | timeout: cut position > 8 mm 1, timeout: pieces 1/2 1, end_flag: pieces 1/2 1, end_flag: cut position > 8 mm 1, success 1 | 11.3 | disagree 3, agree 2 |
| stiffness_ood | 5 | 4 | success 4, end_flag: pieces 1/2 1 | 3.0 | agree 3, disagree 2 |

## S3 DPstate: 0/9 success (Wilson 95% 0.00–0.30); latency mean 31.3 ms (per-trial p95 median 36.3 ms); sim time median 32.3 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| I1_three_pieces | 3 | 0 | end_flag: pieces 2/3 3 | 17.6 | skipped 3 |
| I2_cut_at_third | 3 | 0 | end_flag: cut position > 8 mm 3 | 28.2 | skipped 3 |
| I3_trim_tip_then_halve | 3 | 0 | end_flag: pieces 2/3 3 | 3.8 | skipped 3 |

## S3 DPimage: 0/9 success (Wilson 95% 0.00–0.30); latency mean 34.7 ms (per-trial p95 median 37.8 ms); sim time median 32.0 s

| cell | N | success | outcomes | median cut error (mm) | posthoc vision_separated vs oracle |
|---|---:|---:|---|---:|---|
| I1_three_pieces | 3 | 0 | end_flag: pieces 2/3 3 | 23.3 | skipped 3 |
| I2_cut_at_third | 3 | 0 | end_flag: pieces 1/2 2, end_flag: cut position > 8 mm 1 | 17.0 | skipped 3 |
| I3_trim_tip_then_halve | 3 | 0 | end_flag: pieces 2/3 3 | 3.0 | skipped 3 |

