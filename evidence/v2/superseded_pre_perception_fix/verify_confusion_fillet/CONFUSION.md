# Vision separation verifier vs fracture-graph truth

| | truth: separated | truth: NOT separated |
|---|---:|---:|
| vision: separated | TP 7 | FP 1 |
| vision: NOT separated | FN 0 | TN 16 |

No judgement (episode failed before verify): 2

| case | truth broken fraction | follow ratio | vision | truth | episode success | failure |
|---|---:|---:|---|---|---|---|
| full_cut_seed500 | 1.00 | 0.188 | False | False | False | TASK_NOT_COMPLETED |
| full_cut_seed501 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed502 | 1.00 |  | None | None | False | UNSUPPORTED_SEAM_ORIENTATION |
| full_cut_seed503 | 1.00 | 0.195 | False | False | False | TASK_NOT_COMPLETED |
| full_cut_seed504 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed505 | 0.96 | 0.086 | False | False | False | TASK_NOT_COMPLETED |
| full_cut_seed506 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed507 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed508 | 0.53 |  | None | None | False | UNSUPPORTED_SEAM_ORIENTATION |
| full_cut_seed509 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed510 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed511 | 1.00 | 0.000 | True | True | True |  |
| short_cut_1.0s_seed520 | 0.00 | 0.055 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_1.0s_seed521 | 0.00 | 0.043 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_3.0s_seed520 | 0.00 | 0.048 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_3.0s_seed521 | 0.00 | 0.048 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed520 | 0.36 | 0.041 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed521 | 0.36 | 0.031 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_6.5s_seed520 | 0.69 | 0.076 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_6.5s_seed521 | 0.70 | 0.030 | True | False | False | VERIFIED_BUT_NOT_SEPARATED: evaluator graph shows intact seam links |
| tough_gc60_seed531 | 0.45 | 0.080 | False | False | False | TASK_NOT_COMPLETED |
| tough_gc90_seed532 | 0.18 | 0.081 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_7mm_seed540 | 0.78 | 0.082 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_9mm_seed541 | 0.73 | 0.057 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_11mm_seed542 | 0.57 | 0.064 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_13mm_seed543 | 0.43 | 0.043 | False | False | False | TASK_NOT_COMPLETED |
