# Replay before/after (v3 skills vs integrated v4 skills), dev seeds; stopped 03:19 on boss order

| kind | round-1 trace | dev seed | v3 skills | integrated | integrated code |
|---|---|---|---|---|---|
| slip_push_weak | 71001 | 48411 | OK | OK | 6102225 |
| slip_push_weak | 71001 | 48431 | OK | OK | 6102225 |
| shape_ood | 71400 | 48409 | OK | OK | 6102225 |
| shape_ood | 71400 | 48429 | TISSUE_SLIP | OK | 6102225 |
| shape_ood | 71401 | 48410 | RECOVER_RETRACT_PATH_BLOCKED | OK | 6102225 |
| shape_ood | 71401 | 48430 | TISSUE_SLIP | OK | 6102225 |
| stiffness_ood | 71500 | 48416 | OK | - | - |
| stiffness_ood | 71500 | 48436 | EVAL_FAIL | OK | 6102225 |
| push_occlusion_sync | 71600 | 48415 | OK | OK | 6102225 |
| push_occlusion_sync | 71600 | 48435 | OK | OK | 6102225 |
| bump_after_cut | 71700 | 48412 | OK | OK | 6102225 |
| bump_after_cut | 71700 | 48432 | OK | RECOVER_FAILED | 6102225 |
| I1_three_pieces | 72100 | 48404 | EVAL_FAIL | OK | 6102225 |
| I1_three_pieces | 72100 | 48424 | EVAL_FAIL | OK | 6102225 |
| I1_three_pieces | 72101 | 48400 | OK | OK | 6102225 |
| I1_three_pieces | 72101 | 48420 | EVAL_FAIL | OK | 6102225 |
| I1_three_pieces | 72102 | 48401 | OK | OK | 6102225 |
| I1_three_pieces | 72102 | 48421 | FORBIDDEN_CONTACT | OK | 6102225 |
| I1_three_pieces | 72105 | 48402 | OK | OK | 6102225 |
| I1_three_pieces | 72105 | 48422 | OK | OK | 6102225 |
| I1_three_pieces | 72106 | 48403 | METHOD_ABORTED | OK | 6102225 |
| I1_three_pieces | 72106 | 48423 | METHOD_ABORTED | OK | 6102225 |
| I2_cut_at_third | 72200 | 48413 | METHOD_ABORTED | METHOD_ABORTED | 6102225 |
| I2_cut_at_third | 72200 | 48433 | METHOD_ABORTED | OK | 6102225 |
| I2_cut_at_third | 72205 | 48414 | METHOD_ABORTED | OK | 6102225 |
| I2_cut_at_third | 72205 | 48434 | METHOD_ABORTED | OK | 6102225 |
| I3_trim_tip_then_halve | 72300 | 48405 | OK | OK | 6102225 v4cuts |
| I3_trim_tip_then_halve | 72300 | 48425 | EVAL_FAIL | OK | 6102225 v4cuts |
| I3_trim_tip_then_halve | 72301 | 48406 | OK | OK | 6102225 v4cuts |
| I3_trim_tip_then_halve | 72301 | 48426 | RECOVER_RETRACT_PATH_BLOCKED | OK | 6102225 v4cuts |
| I3_trim_tip_then_halve | 72302 | 48408 | EVAL_FAIL | - | - |
| I3_trim_tip_then_halve | 72302 | 48428 | EVAL_FAIL | OK | 6102225 v4cuts |
| I3_trim_tip_then_halve | 72304 | 48407 | OK | - | - |
| I3_trim_tip_then_halve | 72304 | 48427 | EVAL_FAIL | EVAL_FAIL | 6102225 v4cuts |

Paired (same trace, same dev seed): n=31; v3 skills OK 13/31, integrated OK 28/31; fail->OK 16, OK->fail 1.
Without I3 (criterion changed; I3 'integrated' = scripted v4 cuts 0.75/0.375): n=25; v3 11/25, integrated 23/25.
Not reached before the 03:19 stop: 3 of 34 v3-skills replays.
Extra (no v3-skills pair, v4_w1 request S2 recover traces): 71100@48445 OK, 71600@48444 OK, dev/S2_bump_after_cut_AG_seed40607@48441 OK, dev/S2_bump_after_cut_AG_seed40607_r2@48443 OK, dev/S2_push_occlusion_sync_AG_seed40606@48440 OK, dev/S2_push_occlusion_sync_AG_seed40606_r2@48442 OK

## Residual failures on 6102225 (offline cause; truth used for analysis only)
- **Regression (OK -> fail): S2 bump_after_cut trace 71700 @ dev 48432**: TISSUE_SLIP (the bump) -> recover ->
  `RECOVER_FAILED: OBSERVATION_UNCERTAIN persists after retreat`, abort; the meat was already in 2 pieces (0.558/0.442).
  v3 skills on the same seed: recover OK (retract path confirmed, knife parked, pad cleared, 1 observe), then align/cut/
  verify/release OK. Suspect: v4 changes to recover / observe after recover (A2 clear-view or A4). Reported to v4_w1/w2/w6.
- I2 trace 72200 @ dev 48413: verify false negative x3 remains with the 20 mm drag (kerf 0.8/1.3/0.9 mm, follow 0.00, truth
  separated) -> abort (residual A1 FN; v3 skills: same).
- I3 trace 72304 @ dev 48427 (scripted v4 cuts): tip cut 8.4 mm from 0.75 (tolerance 8 mm), 2nd 2.4 mm; tip 3.9 % (> 3 %).
Caveats: dev seeds differ from round 1 (formal seeds were not allowed); replay = same decisions, not a GPT run; I3 rows on
6102225 use scripted cut positions for the v4 I3 definition, so they test the skills, not the agent; 3 of 34 pairs not run
(stopped 03:19 on boss order: formal round 2 needs all CPU).
