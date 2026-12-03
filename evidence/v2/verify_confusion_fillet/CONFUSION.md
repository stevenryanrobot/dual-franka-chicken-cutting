# Vision separation verifier vs fracture-graph truth

| | truth: separated | truth: NOT separated |
|---|---:|---:|
| vision: separated | TP 12 | FP 0 |
| vision: NOT separated | FN 0 | TN 14 |

No judgement (episode failed before verify): 0

| case | truth broken fraction | follow ratio | vision | truth | episode success | failure |
|---|---:|---:|---|---|---|---|
| full_cut_seed500 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed501 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed502 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed503 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed504 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed505 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed506 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed507 | 1.00 | 0.003 | True | True | True |  |
| full_cut_seed508 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed509 | 1.00 | 0.003 | True | True | True |  |
| full_cut_seed510 | 1.00 | 0.001 | True | True | True |  |
| full_cut_seed511 | 1.00 | 0.000 | True | True | True |  |
| short_cut_1.0s_seed520 | 0.00 | 0.047 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_1.0s_seed521 | 0.00 | 0.084 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_3.0s_seed520 | 0.00 | 0.073 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_3.0s_seed521 | 0.00 | 0.075 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed520 | 0.20 | 0.043 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed521 | 0.20 | 0.039 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_6.5s_seed520 | 0.33 | 0.083 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_6.5s_seed521 | 0.33 | 0.087 | False | False | False | TASK_NOT_COMPLETED |
| tough_gc60_seed531 | 0.04 | 0.160 | False | False | False | TASK_NOT_COMPLETED |
| tough_gc90_seed532 | 0.02 | 0.207 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_7mm_seed540 | 0.74 | 0.053 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_9mm_seed541 | 0.68 | 0.042 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_11mm_seed542 | 0.58 | 0.062 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_13mm_seed543 | 0.48 | 0.083 | False | False | False | TASK_NOT_COMPLETED |
