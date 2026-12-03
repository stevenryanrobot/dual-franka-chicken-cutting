# Vision separation verifier vs fracture-graph truth

| | truth: separated | truth: NOT separated |
|---|---:|---:|
| vision: separated | TP 13 | FP 0 |
| vision: NOT separated | FN 0 | TN 16 |

No judgement (episode failed before verify): 0

| case | truth broken fraction | follow ratio | vision | truth | episode success | failure |
|---|---:|---:|---|---|---|---|
| full_cut_seed500 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed501 | 1.00 | 0.021 | True | True | True |  |
| full_cut_seed502 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed503 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed504 | 1.00 | 0.004 | True | True | True |  |
| full_cut_seed505 | 1.00 | 0.003 | True | True | True |  |
| full_cut_seed506 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed507 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed508 | 1.00 | 0.000 | True | True | True |  |
| full_cut_seed509 | 1.00 | 0.008 | True | True | True |  |
| full_cut_seed510 | 1.00 | 0.009 | True | True | True |  |
| full_cut_seed511 | 1.00 | 0.003 | True | True | True |  |
| short_cut_0.5s_seed520 | 0.00 | 0.271 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_0.5s_seed521 | 0.00 | 0.300 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_4.0s_seed520 | 0.00 | 0.264 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_4.0s_seed521 | 0.00 | 0.257 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed520 | 0.33 | 0.197 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_5.0s_seed521 | 0.33 | 0.227 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_7.0s_seed520 | 0.67 | 0.191 | False | False | False | TASK_NOT_COMPLETED |
| short_cut_7.0s_seed521 | 0.67 | 0.204 | False | False | False | TASK_NOT_COMPLETED |
| tough_gc60_seed531 | 0.00 | 0.168 | False | False | False | TASK_NOT_COMPLETED |
| tough_gc80_seed532 | 0.00 | 0.180 | False | False | False | TASK_NOT_COMPLETED |
| short_blade_seed540 | 0.71 | 0.176 | False | False | False | TASK_NOT_COMPLETED |
| short_blade_seed541 | 0.71 | 0.183 | False | False | False | TASK_NOT_COMPLETED |
| noalign_yaw+0.09 | 1.00 | 0.011 | True | True | True |  |
| noalign_yaw+0.10 | 0.86 | 0.139 | False | False | False | TASK_NOT_COMPLETED |
| noalign_yaw+0.11 | 0.57 | 0.181 | False | False | False | TASK_NOT_COMPLETED |
| noalign_yaw-0.10 | 0.86 | 0.106 | False | False | False | TASK_NOT_COMPLETED |
| noalign_yaw-0.12 | 0.76 | 0.136 | False | False | False | TASK_NOT_COMPLETED |
