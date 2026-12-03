# Vision separation verifier vs fracture-graph truth

| | truth: separated | truth: NOT separated |
|---|---:|---:|
| vision: separated | TP 14 | FP 0 |
| vision: NOT separated | FN 1 | TN 11 |

No judgement (episode failed before verify): 0

| case | truth broken fraction | follow ratio | vision | truth | episode success | failure |
|---|---:|---:|---|---|---|---|
| full_cut_seed500 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed501 | 1.00 | 0.010 | True | True | True |  |
| full_cut_seed502 | 1.00 | 0.013 | True | True | True |  |
| full_cut_seed503 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed504 | 1.00 | 0.009 | True | True | True |  |
| full_cut_seed505 | 1.00 | 0.003 | True | True | True |  |
| full_cut_seed506 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed507 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed508 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed509 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed510 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed511 | 1.00 | 0.008 | True | True | True |  |
| short_cut_1.0s_seed520 | 0.00 | 0.265 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_1.0s_seed521 | 0.00 | 0.300 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_3.0s_seed520 | 0.00 | 0.258 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_3.0s_seed521 | 0.00 | 0.284 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed520 | 0.33 | 0.202 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed521 | 0.33 | 0.227 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_6.5s_seed520 | 0.33 | 0.208 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_6.5s_seed521 | 0.33 | 0.229 | False | False | False | TASK_NOT_COMPLETED |
| tough_gc60_seed531 | 1.00 | 0.000 | True | True | True |  |
| tough_gc90_seed532 | 1.00 | 0.033 | False | True | False | TASK_NOT_COMPLETED |
| bottom_hinge_7mm_seed540 | 1.00 | 0.000 | True | True | True |  |
| bottom_hinge_9mm_seed541 | 0.67 | 0.191 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_11mm_seed542 | 0.67 | 0.182 | False | False | False | TASK_NOT_COMPLETED |
| bottom_hinge_13mm_seed543 | 0.67 | 0.203 | False | False | False | TASK_NOT_COMPLETED |
