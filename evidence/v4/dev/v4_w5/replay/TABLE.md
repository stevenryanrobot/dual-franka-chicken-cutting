| label | suite | kind | r1 seed | r1 result | dev seed | replay result | pieces | literal replay diverged | cut err mm | verifies | recov |
|---|---|---|---|---|---|---|---|---|---|---|---|
| integ_6102225 | S2 | bump_after_cut | dev/S2_bump_after_cut_AG_seed40607 | RECOVER_FAILED | 48441 | OK | 2/2 | step 5: step 4 'recover' status OK != trace FAILED | 5.7 | 3 | 1 |
| integ_6102225 | S2 | bump_after_cut | dev/S2_bump_after_cut_AG_seed40607_r2 | METHOD_ABORTED | 48443 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 2.4 | 1 | 0 |
| integ_6102225 | S2 | bump_after_cut | 71700 | METHOD_ABORTED | 48412 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 2.3 | 1 | 0 |
| integ_6102225 | S2 | bump_after_cut | 71700 | METHOD_ABORTED | 48432 | RECOVER_FAILED | 2/2 | step 4: step 4 'retract' not allowed in PAUSED | 3.3 | 0 | 1 |
| integ_6102225 | S2 | push_occlusion_sync | dev/S2_push_occlusion_sync_AG_seed40606 | RECOVER_RETRACT_PATH_BLOCKED | 48440 | OK | 2/2 | step 3: step 3 'recover' not allowed in ALIGNED | 5.4 | 1 | 1 |
| integ_6102225 | S2 | push_occlusion_sync | dev/S2_push_occlusion_sync_AG_seed40606_r2 | OK | 48442 | OK | 2/2 | - | 2.3 | 1 | 1 |
| integ_6102225 | S2 | push_occlusion_sync | 71600 | OK | 48415 | OK | 2/2 | step 7: step 7 'recover' not allowed in CUT_DONE | 2.3 | 1 | 1 |
| integ_6102225 | S2 | push_occlusion_sync | 71600 | OK | 48435 | OK | 2/2 | step 7: step 7 'recover' not allowed in CUT_DONE | 2.4 | 1 | 1 |
| integ_6102225 | S2 | push_occlusion_sync | 71600 | OK | 48444 | OK | 2/2 | step 7: step 7 'recover' not allowed in CUT_DONE | 2.3 | 1 | 1 |
| integ_6102225 | S2 | shape_ood | 71400 | TISSUE_SLIP | 48409 | OK | 2/2 | step 4: step 4 'recover' not allowed in CUT_DONE | 6.5 | 2 | 1 |
| integ_6102225 | S2 | shape_ood | 71400 | TISSUE_SLIP | 48429 | OK | 2/2 | step 4: step 4 'recover' not allowed in CUT_DONE | 6.6 | 2 | 0 |
| integ_6102225 | S2 | shape_ood | 71401 | TISSUE_SLIP | 48410 | OK | 2/2 | step 4: step 4 'recover' not allowed in CUT_DONE | 6.2 | 1 | 0 |
| integ_6102225 | S2 | shape_ood | 71401 | TISSUE_SLIP | 48430 | OK | 2/2 | step 4: step 4 'recover' not allowed in CUT_DONE | 6.3 | 2 | 0 |
| integ_6102225 | S2 | slip_push_strong | 71100 | OK | 48445 | OK | 2/2 | - | 3.4 | 1 | 1 |
| integ_6102225 | S2 | slip_push_weak | 71001 | METHOD_ABORTED | 48411 | OK | 2/2 | step 4: step 4 'retract' not allowed in PAUSED | 2.4 | 1 | 1 |
| integ_6102225 | S2 | slip_push_weak | 71001 | METHOD_ABORTED | 48431 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 2.8 | 1 | 0 |
| integ_6102225 | S2 | stiffness_ood | 71500 | OK | 48436 | OK | 2/2 | step 6: step 5 verify decision False != trace True | 3.3 | 3 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72100 | OK | 48404 | OK | 3/3 | - | 1.1 2.0 | 2 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72100 | OK | 48424 | OK | 3/3 | - | 0.8 3.2 | 2 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72101 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48400 | OK | 3/3 | step 6: step 5 verify decision True != trace False | 1.0 4.4 | 2 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72101 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48420 | OK | 3/3 | step 6: step 5 verify decision True != trace False | 1.1 1.2 | 2 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72102 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48401 | OK | 3/3 | - | 1.3 2.5 | 2 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72102 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48421 | OK | 3/3 | step 6: step 5 verify decision False != trace True | 7.5 1.3 | 3 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72105 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48402 | OK | 3/3 | - | 0.7 2.2 | 2 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72105 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48422 | OK | 3/3 | - | 0.5 3.6 | 2 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72106 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48403 | OK | 3/3 | - | 1.2 2.8 | 2 | 0 |
| integ_6102225 | S3 | I1_three_pieces | 72106 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48423 | OK | 3/3 | - | 1.1 3.4 | 2 | 0 |
| integ_6102225 | S3 | I2_cut_at_third | 72200 | METHOD_ABORTED | 48413 | METHOD_ABORTED | 2/2 | - | 1.0 | 3 | 0 |
| integ_6102225 | S3 | I2_cut_at_third | 72200 | METHOD_ABORTED | 48433 | OK | 2/2 | step 12: step 11 verify decision True != trace False | 6.4 | 2 | 0 |
| integ_6102225 | S3 | I2_cut_at_third | 72205 | METHOD_ABORTED | 48414 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 1.2 | 1 | 0 |
| integ_6102225 | S3 | I2_cut_at_third | 72205 | METHOD_ABORTED | 48434 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 1.3 | 1 | 0 |
| integ_6102225_I3v4cuts | S3 | I3_trim_tip_then_halve | 72300 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48405 | OK | 3/3 | step 4: step 4 'recover' not allowed in CUT_DONE | 2.0 2.2 | 2 | 0 |
| integ_6102225_I3v4cuts | S3 | I3_trim_tip_then_halve | 72300 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48425 | OK | 3/3 | step 4: step 4 'recover' not allowed in CUT_DONE | 0.1 0.6 | 2 | 0 |
| integ_6102225_I3v4cuts | S3 | I3_trim_tip_then_halve | 72301 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48406 | OK | 3/3 | step 4: step 4 'recover' not allowed in CUT_DONE | 0.1 3.8 | 2 | 0 |
| integ_6102225_I3v4cuts | S3 | I3_trim_tip_then_halve | 72301 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48426 | OK | 3/3 | step 4: step 4 'recover' not allowed in CUT_DONE | 0.7 0.6 | 2 | 0 |
| integ_6102225_I3v4cuts | S3 | I3_trim_tip_then_halve | 72302 | OK | 48428 | OK | 3/3 | - | 7.8 1.2 | 2 | 0 |
| integ_6102225_I3v4cuts | S3 | I3_trim_tip_then_halve | 72304 | METHOD_ABORTED | 48427 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 3/3 | step 12: step 11 verify decision True != trace False | 8.4 2.4 | 2 | 0 |
| integ_6874743 | S2 | shape_ood | 71400 | TISSUE_SLIP | 48429 | OK | 2/2 | step 4: step 4 'recover' not allowed in CUT_DONE | 6.6 | 2 | 0 |
| integ_6874743 | S2 | shape_ood | 71401 | TISSUE_SLIP | 48430 | OK | 2/2 | step 4: step 4 'recover' not allowed in CUT_DONE | 6.3 | 2 | 0 |
| integ_6874743 | S3 | I1_three_pieces | 72106 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48423 | OK | 3/3 | - | 1.1 4.0 | 2 | 0 |
| integ_6874743 | S3 | I2_cut_at_third | 72200 | METHOD_ABORTED | 48433 | OK | 2/2 | step 12: step 11 verify decision True != trace False | 6.4 | 2 | 0 |
| integ_6874743 | S3 | I2_cut_at_third | 72205 | METHOD_ABORTED | 48434 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 1.3 | 1 | 0 |
| integ_6874743 | S3 | I3_trim_tip_then_halve | 72301 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48426 | METHOD_ABORTED | 1/3 | step 4: step 4 'recover' not allowed in CUT_DONE | 7.8 12.6 | 4 | 0 |
| v3skills | S2 | bump_after_cut | 71700 | METHOD_ABORTED | 48412 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 2.2 | 1 | 0 |
| v3skills | S2 | bump_after_cut | 71700 | METHOD_ABORTED | 48432 | OK | 2/2 | step 4: step 4 'retract' not allowed in PAUSED | 2.6 | 1 | 1 |
| v3skills | S2 | push_occlusion_sync | 71600 | OK | 48415 | OK | 2/2 | step 7: step 7 'recover' not allowed in CUT_DONE | 0.4 | 1 | 1 |
| v3skills | S2 | push_occlusion_sync | 71600 | OK | 48435 | OK | 2/2 | step 7: step 7 'recover' not allowed in CUT_DONE | 2.3 | 1 | 1 |
| v3skills | S2 | shape_ood | 71400 | TISSUE_SLIP | 48409 | OK | 2/2 | step 10: step 9 'cut' status OK != trace FAILED | 6.3 | 1 | 2 |
| v3skills | S2 | shape_ood | 71400 | TISSUE_SLIP | 48429 | TISSUE_SLIP | 1/2 | - | 5.8 | 0 | 2 |
| v3skills | S2 | shape_ood | 71401 | TISSUE_SLIP | 48410 | RECOVER_RETRACT_PATH_BLOCKED | 1/2 | step 5: step 5 'align' not allowed in PAUSED | 5.9 | 0 | 1 |
| v3skills | S2 | shape_ood | 71401 | TISSUE_SLIP | 48430 | TISSUE_SLIP | 1/2 | - | 6.0 | 0 | 2 |
| v3skills | S2 | slip_push_weak | 71001 | METHOD_ABORTED | 48411 | OK | 2/2 | step 4: step 4 'retract' not allowed in PAUSED | 2.4 | 1 | 1 |
| v3skills | S2 | slip_push_weak | 71001 | METHOD_ABORTED | 48431 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 2.9 | 1 | 0 |
| v3skills | S2 | stiffness_ood | 71500 | OK | 48416 | OK | 2/2 | step 6: step 5 verify decision False != trace True | 3.8 | 2 | 0 |
| v3skills | S2 | stiffness_ood | 71500 | OK | 48436 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 1/2 | - | 3.2 | 1 | 0 |
| v3skills | S3 | I1_three_pieces | 72100 | OK | 48404 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 3/3 | - | 1.2 11.3 | 2 | 0 |
| v3skills | S3 | I1_three_pieces | 72100 | OK | 48424 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 3/3 | step 12: step 11 verify decision False != trace True | 0.8 8.3 | 3 | 0 |
| v3skills | S3 | I1_three_pieces | 72101 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48400 | OK | 3/3 | step 6: step 5 verify decision True != trace False | 1.0 6.2 | 2 | 0 |
| v3skills | S3 | I1_three_pieces | 72101 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48420 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 3/3 | - | 1.2 11.4 | 3 | 0 |
| v3skills | S3 | I1_three_pieces | 72102 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48401 | OK | 3/3 | - | 1.4 3.0 | 2 | 0 |
| v3skills | S3 | I1_three_pieces | 72102 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48421 | FORBIDDEN_CONTACT | 1/3 | step 4: step 4 'retract' not allowed in PAUSED | 7.3 | 0 | 0 |
| v3skills | S3 | I1_three_pieces | 72105 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48402 | OK | 3/3 | - | 0.7 2.9 | 2 | 0 |
| v3skills | S3 | I1_three_pieces | 72105 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48422 | OK | 3/3 | step 10: step 10 'retract' not allowed in PAUSED | 0.5 3.0 | 2 | 1 |
| v3skills | S3 | I1_three_pieces | 72106 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48403 | METHOD_ABORTED | 2/3 | step 6: step 5 verify decision False != trace True | 1.3 | 3 | 0 |
| v3skills | S3 | I1_three_pieces | 72106 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48423 | METHOD_ABORTED | 2/3 | step 6: step 5 verify decision False != trace True | 1.4 | 3 | 0 |
| v3skills | S3 | I2_cut_at_third | 72200 | METHOD_ABORTED | 48413 | METHOD_ABORTED | 2/2 | - | 9.0 | 3 | 0 |
| v3skills | S3 | I2_cut_at_third | 72200 | METHOD_ABORTED | 48433 | METHOD_ABORTED | 2/2 | - | 0.9 | 3 | 0 |
| v3skills | S3 | I2_cut_at_third | 72205 | METHOD_ABORTED | 48414 | METHOD_ABORTED | 2/2 | - | 1.3 | 3 | 0 |
| v3skills | S3 | I2_cut_at_third | 72205 | METHOD_ABORTED | 48434 | METHOD_ABORTED | 2/2 | - | 1.3 | 3 | 0 |
| v3skills | S3 | I3_trim_tip_then_halve | 72300 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48405 | OK | 3/3 | step 4: step 4 'recover' not allowed in CUT_DONE | 1.8 3.9 | 2 | 0 |
| v3skills | S3 | I3_trim_tip_then_halve | 72300 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48425 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 2/3 | - | 8.1 0.5 | 2 | 1 |
| v3skills | S3 | I3_trim_tip_then_halve | 72301 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48406 | OK | 3/3 | step 15: step 14 verify decision False != trace True | 1.1 3.7 | 3 | 1 |
| v3skills | S3 | I3_trim_tip_then_halve | 72301 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48426 | RECOVER_RETRACT_PATH_BLOCKED | 1/3 | step 5: step 5 'align' not allowed in PAUSED | 6.2 | 0 | 1 |
| v3skills | S3 | I3_trim_tip_then_halve | 72302 | OK | 48408 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 2/3 | step 4: step 4 'retract' not allowed in PAUSED | 5.9 4.4 | 2 | 1 |
| v3skills | S3 | I3_trim_tip_then_halve | 72302 | OK | 48428 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 2/3 | step 4: step 4 'retract' not allowed in PAUSED | 6.9 4.7 | 2 | 1 |
| v3skills | S3 | I3_trim_tip_then_halve | 72304 | METHOD_ABORTED | 48407 | OK | 3/3 | step 12: step 11 verify decision True != trace False | 0.8 4.3 | 2 | 0 |
| v3skills | S3 | I3_trim_tip_then_halve | 72304 | METHOD_ABORTED | 48427 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 2/3 | step 12: step 11 verify decision True != trace False | 5.3 10.9 | 2 | 0 |
| w1_A1_drag20 | S3 | I2_cut_at_third | 72205 | METHOD_ABORTED | 48414 | OK | 2/2 | step 6: step 5 verify decision True != trace False | 1.2 | 1 | 0 |

| label | suite | kind | success |
|---|---|---|---|
| integ_6102225 | S2 | bump_after_cut | 3/4 |
| integ_6102225 | S2 | push_occlusion_sync | 5/5 |
| integ_6102225 | S2 | shape_ood | 4/4 |
| integ_6102225 | S2 | slip_push_strong | 1/1 |
| integ_6102225 | S2 | slip_push_weak | 2/2 |
| integ_6102225 | S2 | stiffness_ood | 1/1 |
| integ_6102225 | S3 | I1_three_pieces | 10/10 |
| integ_6102225 | S3 | I2_cut_at_third | 3/4 |
| integ_6102225_I3v4cuts | S3 | I3_trim_tip_then_halve | 5/6 |
| integ_6874743 | S2 | shape_ood | 2/2 |
| integ_6874743 | S3 | I1_three_pieces | 1/1 |
| integ_6874743 | S3 | I2_cut_at_third | 2/2 |
| integ_6874743 | S3 | I3_trim_tip_then_halve | 0/1 |
| v3skills | S2 | bump_after_cut | 2/2 |
| v3skills | S2 | push_occlusion_sync | 2/2 |
| v3skills | S2 | shape_ood | 1/4 |
| v3skills | S2 | slip_push_weak | 2/2 |
| v3skills | S2 | stiffness_ood | 1/2 |
| v3skills | S3 | I1_three_pieces | 4/10 |
| v3skills | S3 | I2_cut_at_third | 0/4 |
| v3skills | S3 | I3_trim_tip_then_halve | 3/8 |
| w1_A1_drag20 | S3 | I2_cut_at_third | 1/1 |
