| variant | kind | N | success | RELEASED_UNVERIFIED | other fails | mean cuts | probe FN | probe FP | per-seed |
|---|---|---|---|---|---|---|---|---|---|
| integrate | I1_three_pieces | 2 | 2 | 0 | Counter() | 2.00 | 0 | 0 | 49540:S 49541:S |
| master | I1_three_pieces | 2 | 1 | 1 | Counter() | 2.00 | 3 | 0 | 49540:S 49541:RELEASED |
| integrate | I2_cut_at_third | 2 | 2 | 0 | Counter() | 1.00 | 0 | 0 | 49542:S 49543:S |
| master | I2_cut_at_third | 2 | 1 | 1 | Counter() | 1.00 | 1 | 0 | 49542:RELEASED 49543:S |
| integrate | I3_trim_tip_then_halve | 2 | 2 | 0 | Counter() | 2.00 | 0 | 2 | 49544:S 49545:S |
| master | I3_trim_tip_then_halve | 2 | 1 | 0 | Counter({'EVAL_FAILED_AFTER_METHOD_COMPLETE': 1}) | 2.00 | 0 | 2 | 49544:EVAL_FAI 49545:S |
| integrate | bump_after_cut | 2 | 0 | 0 | Counter({'RECOVER_FAILED': 2}) | 1.50 | 2 | 0 | 49534:RECOVER_ 49535:RECOVER_ |
| master | bump_after_cut | 2 | 1 | 1 | Counter() | 2.00 | 3 | 0 | 49534:S 49535:RELEASED |
| integrate | lateral_offset | 8 | 8 | 0 | Counter() | 1.00 | 0 | 0 | 49526:S 49527:S 49546:S 49547:S 49548:S 49549:S 49550:S 49551:S |
| master | lateral_offset | 8 | 7 | 1 | Counter() | 1.62 | 6 | 0 | 49526:RELEASED 49527:S 49546:S 49547:S 49548:S 49549:S 49550:S 49551:S |
| integrate | lens_occlusion | 2 | 2 | 0 | Counter() | 2.00 | 0 | 0 | 49524:S 49525:S |
| master | lens_occlusion | 2 | 2 | 0 | Counter() | 2.00 | 0 | 0 | 49524:S 49525:S |
| integrate | normal | 12 | 12 | 0 | Counter() | 1.00 | 0 | 0 | 49500:S 49501:S 49502:S 49503:S 49504:S 49505:S 49506:S 49507:S 49508:S 49509:S 49510:S 49511:S |
| master | normal | 12 | 11 | 0 | Counter({'RECOVER_RETRACT_PATH_BLOCKED': 1}) | 1.00 | 0 | 0 | 49500:S 49501:S 49502:S 49503:S 49504:S 49505:S 49506:S 49507:S 49508:S 49509:RECOVER_ 49510:S 49511:S |
| integrate | push_occlusion_sync | 2 | 2 | 0 | Counter() | 2.00 | 0 | 0 | 49532:S 49533:S |
| master | push_occlusion_sync | 2 | 1 | 0 | Counter({'TISSUE_SLIP': 1}) | 2.50 | 0 | 0 | 49532:S 49533:TISSUE_S |
| integrate | shape_ood | 2 | 2 | 0 | Counter() | 1.00 | 0 | 0 | 49528:S 49529:S |
| master | shape_ood | 2 | 1 | 0 | Counter({'RECOVER_RETRACT_PATH_BLOCKED': 1}) | 1.50 | 0 | 0 | 49528:RECOVER_ 49529:S |
| integrate | slip_push_strong | 2 | 2 | 0 | Counter() | 2.00 | 0 | 0 | 49522:S 49523:S |
| master | slip_push_strong | 2 | 2 | 0 | Counter() | 2.00 | 0 | 0 | 49522:S 49523:S |
| integrate | slip_push_weak | 2 | 2 | 0 | Counter() | 1.00 | 0 | 0 | 49520:S 49521:S |
| master | slip_push_weak | 2 | 2 | 0 | Counter() | 1.00 | 0 | 0 | 49520:S 49521:S |
| integrate | stiffness_ood | 2 | 2 | 0 | Counter() | 1.50 | 0 | 0 | 49530:S 49531:S |
| master | stiffness_ood | 2 | 1 | 1 | Counter() | 2.00 | 2 | 0 | 49530:S 49531:RELEASED |
