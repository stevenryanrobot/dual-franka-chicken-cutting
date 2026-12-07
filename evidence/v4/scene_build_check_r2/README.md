# Round 2 scene-build check (2026-12-07 00:15 EST, code 756abc8)

Only `Simulation(Config.load(**overrides))` per formal scene (no method, no stepping). Scenes: 140; not buildable: **1**.

| suite | kind | seeds | n | not buildable |
|---|---|---|---|---|
| S1 | normal | 70100–70129 | 30 | 70112 |
| S2 | slip_push_weak | 71010–71014 | 5 | – |
| S2 | slip_push_strong | 71110–71114 | 5 | – |
| S2 | lens_occlusion | 71210–71214 | 5 | – |
| S2 | lateral_offset | 71310–71314 | 5 | – |
| S2 | shape_ood | 71410–71414 | 5 | – |
| S2 | stiffness_ood | 71510–71514 | 5 | – |
| S2 | push_occlusion_sync | 71610–71614 | 5 | – |
| S2 | bump_after_cut | 71710–71714 | 5 | – |
| S3 | I1_three_pieces | 72110–72119 | 10 | – |
| S3 | I2_cut_at_third | 72210–72219 | 10 | – |
| S3 | I3_trim_tip_then_halve | 72310–72319 | 10 | – |
| G | G_nominal | 73010–73019 | 10 | – |
| G | G_resist_low | 73110–73119 | 10 | – |
| G | G_resist_high | 73210–73219 | 10 | – |
| G | G_offset | 73310–73319 | 10 | – |

## Errors

- S1/normal/70112: `ValueError: fillet stiffness too high for mass scaling at 1 ms`
