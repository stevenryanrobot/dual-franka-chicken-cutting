# Vision separation verifier vs fracture-graph truth

| | truth: separated | truth: NOT separated |
|---|---:|---:|
| vision: separated | TP 12 | FP 2 |
| vision: NOT separated | FN 0 | TN 12 |

No judgement (episode failed before verify): 0

| case | truth broken fraction | follow ratio | vision | truth | episode success | failure |
|---|---:|---:|---|---|---|---|
| full_cut_seed500 | 1.00 | 0.001 | True | True | True |  |
| full_cut_seed501 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed502 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed503 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed504 | 1.00 | 0.004 | True | True | True |  |
| full_cut_seed505 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed506 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed507 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed508 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed509 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed510 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed511 | 1.00 | 0.000 | True | True | True |  |
| short_cut_1.0s_seed520 | 0.00 | 0.046 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_1.0s_seed521 | 0.00 | 0.076 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_3.0s_seed520 | 0.00 | 0.070 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_3.0s_seed521 | 0.00 | 0.081 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed520 | 0.36 | 0.061 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed521 | 0.35 | 0.046 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_6.5s_seed520 | 0.68 | 0.045 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_6.5s_seed521 | 0.69 | 0.026 | True | False | False | VERIFIED_BUT_NOT_SEPARATED: evaluator graph shows intact seam links |
| tough_gc60_seed531 | 0.24 | 0.043 | False | False | False | TASK_NOT_COMPLETED |
| tough_gc90_seed532 | 0.21 | 0.006 | True | False | False | VERIFIED_BUT_NOT_SEPARATED: evaluator graph shows intact seam links |
| bottom_hinge_7mm_seed540 | 0.74 | 0.055 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_9mm_seed541 | 0.71 | 0.054 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_11mm_seed542 | 0.64 | 0.071 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_13mm_seed543 | 0.51 | 0.058 | False | False | False | TASK_NOT_COMPLETED |
