# Recover-skill disturbance scenarios (RGB-D, rule planner, vision_probe verification)

| scenario | expected | outcome | failure | recoveries | broken | vision_verified | skill sequence |
|---|---|---|---|---:|---:|---|---|
| occlusion_2.5s_during_cut | recover -> complete | COMPLETE |  | 1 | 1.00 | True | observe:OK stabilize:OK align:OK cut:FAILED recover:OK align:OK cut:OK retract:OK verify:OK release:OK |
| occlusion_6s_during_cut | recover (several observe attempts) -> complete | COMPLETE |  | 1 | 1.00 | True | observe:OK stabilize:OK align:OK cut:FAILED recover:OK align:OK cut:OK retract:OK verify:OK release:OK |
| occlusion_persistent | recover fails safely -> abort | ABORTED/FAILED | RECOVER_FAILED: OBSERVATION_UNCERTAIN persists after retreat | 0 | 0.00 | False | observe:OK stabilize:OK align:OK cut:FAILED recover:FAILED abort:OK |
| slip_push_2.5N_early | recover -> complete | COMPLETE |  | 1 | 1.00 | True | observe:OK stabilize:OK align:OK cut:FAILED recover:OK align:OK cut:OK retract:OK verify:OK release:OK |
| slip_push_2.5N_late | recover -> complete | COMPLETE |  | 0 | 1.00 | True | observe:OK stabilize:OK align:OK cut:OK retract:OK verify:OK release:OK |
| slip_push_2.5N_seed501 | recover -> complete | ABORTED/FAILED | TASK_NOT_COMPLETED | 0 | 1.00 | False | observe:OK stabilize:OK align:OK cut:OK retract:OK verify:OK observe:OK stabilize:OK align:OK cut:OK retract:OK verify:OK observe:OK stabilize:OK align:OK cut:OK retract:OK verify:OK release:OK |
| slip_push_3.5N_lost | tissue leaves workspace -> recover fails safely -> abort | ABORTED/FAILED | RECOVER_FAILED: OBSERVATION_UNCERTAIN persists after retreat | 0 | 0.00 | False | observe:OK stabilize:OK align:OK cut:FAILED recover:FAILED abort:OK |
| knife_overload_15N | overload: no recover offered -> abort | ABORTED/FAILED | KNIFE_OVERLOAD | 0 | 0.00 | False | observe:OK stabilize:OK align:OK cut:FAILED abort:OK |
