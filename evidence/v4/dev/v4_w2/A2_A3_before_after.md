# v4_w2 — A2 (multi-cut occlusion) + A3 (I3 definition): development before/after

All runs on v4_w2 development seeds only (tuning 48000–48199, held-out 48200–48399). No parameter was tuned: the A2
change has no numeric parameter, and the A3 fractions were chosen from the mass distribution of scene construction on
48000–48399 before any episode ran. No GPT. No formal seed was touched.

**Scripted sequences** (`scripts/v4/w2_dev_episode.py`, a library mechanics check, NOT a method): the instruction's
lines in order — observe, stabilize, align(f), cut, retract, verify per line, then release — with the decisions the
round-1 AG made: after a recoverable fault `recover` then the same align/cut; after NOT separated up to two re-cut
passes on the same line (dev script v2; v1 released at once, its affected episodes are in `superseded_script_v1/`).
- **before** = the v3 behaviour: same code with `SkillExecutor.CLEAR_VIEW=False`; I3 with the v3 definition
  (lines 0.8 then the default/null line, judged by the v3 criterion).
- **after** = v4_w2 code (clear_view v2); I3 with the v4 definition (0.75, then align(0.375); v4 criterion).
  Episodes run with clear_view v1 that had a recover or a NOT-separated verify (the only paths where v2 differs) are in
  `superseded_clear_view_v1/` and were rerun.
- **after_w6E** = v4_w2 code + v4_w6 A4 (c6af24c: lateral tracking frozen once the blade is embedded), i.e. what
  integration will contain; I3 only.
- I2 has a single cut, so the A2 change cannot act before release; I2 "after" doubles as the regression check.
- "cut geometry OK" = the oracle part of success (valid pieces, no strips, every cut within 8 mm) regardless of the
  method's own verify. The gap to "success" is mostly vision_probe false negatives (A1, v4_w1).

## Scripted skill sequences (dev only, not a method) — generated 2026-12-07 02:42

| instruction | variant | seed set | N | success | cut geometry OK (pieces+strips+8 mm) | cut errors mm (cut1 / cut2): median, max | failures |
|---|---|---|---|---|---|---|---|
| I1_three_pieces | after | tuning 48000-199 | 5 | 4/5 | 4/5 | 1.0, 1.1 / 3.4, 11.5 | EVAL_FAILED_AFTER_METHOD_COMPLETE×1 |
| I1_three_pieces | after | held-out 48200-399 | 5 | 5/5 | 5/5 | 1.0, 1.3 / 2.6, 4.0 | - |
| I1_three_pieces | before | tuning 48000-199 | 5 | 4/5 | 4/5 | 1.0, 1.1 / 4.9, 11.7 | EVAL_FAILED_AFTER_METHOD_COMPLETE×1 |
| I1_three_pieces | before | held-out 48200-399 | 5 | 2/5 | 3/5 | 1.0, 1.3 / 3.1, 14.4 | OBSERVATION_UNCERTAIN×1, EVAL_FAILED_AFTER_METHOD_COMPLETE×1, RELEASED_UNVERIFIED×1 |
| I2_cut_at_third | after | tuning 48000-199 | 5 | 3/5 | 5/5 | 1.0, 1.1 | RELEASED_UNVERIFIED×2 |
| I2_cut_at_third | after | held-out 48200-399 | 5 | 4/5 | 5/5 | 1.0, 1.3 | RELEASED_UNVERIFIED×1 |
| I3_trim_tip_then_halve | after | tuning 48000-199 | 5 | 1/5 | 2/5 | 5.9, 6.2 / 8.5, 8.9 | RECOVER_RETRACT_PATH_BLOCKED×1, OBSERVATION_UNCERTAIN×1, RELEASED_UNVERIFIED×1, FORBIDDEN_CONTACT×1 |
| I3_trim_tip_then_halve | after | held-out 48200-399 | 5 | 3/5 | 4/5 | 0.8, 6.1 / 1.2, 7.8 | FORBIDDEN_CONTACT×1, RELEASED_UNVERIFIED×1 |
| I3_trim_tip_then_halve | after_w6E | tuning 48000-199 | 5 | 1/5 | 3/5 | 5.9, 6.2 / 0.5, 8.7 | RELEASED_UNVERIFIED×3, EVAL_FAILED_AFTER_METHOD_COMPLETE×1 |
| I3_trim_tip_then_halve | after_w6E | held-out 48200-399 | 5 | 0/5 | 4/5 | 2.8, 6.1 / 0.5, 8.4 | RELEASED_UNVERIFIED×5 |
| I3_trim_tip_then_halve | before | tuning 48000-199 | 5 | 1/5 | 1/5 | 6.5, 8.1 / 10.9, 12.7 | EVAL_FAILED_AFTER_METHOD_COMPLETE×1, RELEASED_UNVERIFIED×2, SUPPORT_NOT_ESTABLISHED×1 |
| I3_trim_tip_then_halve | before | held-out 48200-399 | 5 | 1/5 | 1/5 | 0.6, 6.9 / 5.9, 8.8 | EVAL_FAILED_AFTER_METHOD_COMPLETE×2, RECOVER_RETRACT_PATH_BLOCKED×1, RELEASED_UNVERIFIED×1 |

Per episode:
- I1_three_pieces_after 48000: OK; geometry OK; errors ['0.8', '3.2'] mm; mass [50.3, 37.7, 12.1] %
- I1_three_pieces_after 48001: OK; geometry OK; errors ['1.1', '3.4'] mm; mass [51.5, 37.0, 11.5] %
- I1_three_pieces_after 48002: OK; geometry OK; errors ['1.0', '2.3'] mm; mass [50.0, 37.3, 12.7] %
- I1_three_pieces_after 48003: OK; geometry OK; errors ['0.8', '4.7'] mm; mass [51.4, 38.0, 10.7] %
- I1_three_pieces_after 48004: EVAL_FAILED_AFTER_METHOD_COMPLETE; geometry bad; errors ['1.0', '11.5'] mm; mass [54.6, 36.8, 8.6] %
- I1_three_pieces_after 48200: OK; geometry OK; errors ['0.9', '2.5'] mm; mass [50.7, 37.6, 11.6] %
- I1_three_pieces_after 48201: OK; geometry OK; errors ['0.8', '3.6'] mm; mass [51.6, 37.7, 10.8] %
- I1_three_pieces_after 48202: OK; geometry OK; errors ['1.0', '2.3'] mm; mass [50.1, 37.4, 12.5] %
- I1_three_pieces_after 48203: OK; geometry OK; errors ['1.0', '2.6'] mm; mass [50.7, 37.7, 11.6] %
- I1_three_pieces_after 48204: OK; geometry OK; errors ['1.3', '4.0'] mm; mass [51.9, 36.5, 11.0] %
- I1_three_pieces_before 48000: OK; geometry OK; errors ['0.8', '4.9'] mm; mass [51.3, 37.7, 11.1] %
- I1_three_pieces_before 48001: OK; geometry OK; errors ['1.1', '2.8'] mm; mass [50.9, 37.0, 12.2] %
- I1_three_pieces_before 48002: OK; geometry OK; errors ['1.0', '2.6'] mm; mass [50.3, 37.3, 12.4] %
- I1_three_pieces_before 48003: OK; geometry OK; errors ['0.8', '6.7'] mm; mass [52.4, 38.0, 9.6] %
- I1_three_pieces_before 48004: EVAL_FAILED_AFTER_METHOD_COMPLETE; geometry bad; errors ['1.0', '11.7'] mm; mass [54.9, 36.8, 8.3] %
- I1_three_pieces_before 48200: OK; geometry OK; errors ['0.9', '2.5'] mm; mass [50.7, 37.6, 11.6] %
- I1_three_pieces_before 48201: OBSERVATION_UNCERTAIN; geometry OK; errors ['0.8', '3.1'] mm; mass [50.8, 37.7, 11.5] %
- I1_three_pieces_before 48202: EVAL_FAILED_AFTER_METHOD_COMPLETE; geometry bad; errors ['1.0', '14.4'] mm; mass [55.8, 37.4, 6.8] %
- I1_three_pieces_before 48203: OK; geometry OK; errors ['1.0', '2.6'] mm; mass [50.7, 37.7, 11.6] %
- I1_three_pieces_before 48204: RELEASED_UNVERIFIED; geometry bad; errors ['1.3', '5.6'] mm; mass [62.9, 36.5] %
- I2_cut_at_third_after 48000: OK; geometry OK; errors ['0.8'] mm; mass [62.3, 37.7] %
- I2_cut_at_third_after 48001: RELEASED_UNVERIFIED; geometry OK; errors ['1.1'] mm; mass [63.0, 37.0] %
- I2_cut_at_third_after 48002: OK; geometry OK; errors ['1.0'] mm; mass [62.7, 37.3] %
- I2_cut_at_third_after 48003: OK; geometry OK; errors ['0.8'] mm; mass [62.0, 38.0] %
- I2_cut_at_third_after 48004: RELEASED_UNVERIFIED; geometry OK; errors ['1.0'] mm; mass [63.2, 36.8] %
- I2_cut_at_third_after 48200: OK; geometry OK; errors ['0.9'] mm; mass [62.4, 37.6] %
- I2_cut_at_third_after 48201: OK; geometry OK; errors ['0.8'] mm; mass [62.3, 37.7] %
- I2_cut_at_third_after 48202: OK; geometry OK; errors ['1.0'] mm; mass [62.6, 37.4] %
- I2_cut_at_third_after 48203: OK; geometry OK; errors ['1.0'] mm; mass [62.3, 37.7] %
- I2_cut_at_third_after 48204: RELEASED_UNVERIFIED; geometry OK; errors ['1.3'] mm; mass [62.9, 36.5] %
- I3_trim_tip_then_halve_after 48000: RECOVER_RETRACT_PATH_BLOCKED; geometry bad; errors ['5.9', '8.9'] mm; mass [95.1, 4.9] %
- I3_trim_tip_then_halve_after 48001: OK; geometry OK; errors ['5.9', '4.7'] mm; mass [50.0, 45.4, 4.6] %
- I3_trim_tip_then_halve_after 48002: OBSERVATION_UNCERTAIN; geometry bad; errors ['1.0', '-'] mm; mass [92.8, 7.2] %
- I3_trim_tip_then_halve_after 48003: RELEASED_UNVERIFIED; geometry OK; errors ['5.9', '0.3'] mm; mass [49.6, 45.9, 4.5] %
- I3_trim_tip_then_halve_after 48004: FORBIDDEN_CONTACT; geometry bad; errors ['6.2', '8.5'] mm; mass [53.5, 41.6, 4.9] %
- I3_trim_tip_then_halve_after 48200: FORBIDDEN_CONTACT; geometry bad; errors ['4.8', '7.8'] mm; mass [95.3, 4.7] %
- I3_trim_tip_then_halve_after 48201: OK; geometry OK; errors ['6.1', '2.4'] mm; mass [48.4, 47.1, 4.4] %
- I3_trim_tip_then_halve_after 48202: OK; geometry OK; errors ['0.1', '0.8'] mm; mass [46.8, 46.4, 6.8] %
- I3_trim_tip_then_halve_after 48203: OK; geometry OK; errors ['0.2', '1.2'] mm; mass [47.6, 46.0, 6.3] %
- I3_trim_tip_then_halve_after 48204: RELEASED_UNVERIFIED; geometry OK; errors ['0.8', '0.4'] mm; mass [46.7, 46.6, 6.7] %
- I3_trim_tip_then_halve_after_w6E 48000: RELEASED_UNVERIFIED; geometry OK; errors ['5.9', '0.3'] mm; mass [49.4, 45.7, 4.9] %
- I3_trim_tip_then_halve_after_w6E 48001: OK; geometry OK; errors ['6.0', '0.5'] mm; mass [49.3, 46.1, 4.6] %
- I3_trim_tip_then_halve_after_w6E 48002: RELEASED_UNVERIFIED; geometry OK; errors ['0.1', '0.0'] mm; mass [47.4, 45.4, 6.9] %
- I3_trim_tip_then_halve_after_w6E 48003: EVAL_FAILED_AFTER_METHOD_COMPLETE; geometry bad; errors ['5.9', '8.7'] mm; mass [53.0, 42.4, 4.5] %
- I3_trim_tip_then_halve_after_w6E 48004: RELEASED_UNVERIFIED; geometry bad; errors ['6.2', '8.1'] mm; mass [52.5, 41.8, 4.9] %
- I3_trim_tip_then_halve_after_w6E 48200: RELEASED_UNVERIFIED; geometry bad; errors ['5.5', '8.4'] mm; mass [54.3, 41.2, 4.5] %
- I3_trim_tip_then_halve_after_w6E 48201: RELEASED_UNVERIFIED; geometry OK; errors ['6.1', '0.5'] mm; mass [49.1, 46.5, 4.4] %
- I3_trim_tip_then_halve_after_w6E 48202: RELEASED_UNVERIFIED; geometry OK; errors ['0.1', '4.0'] mm; mass [51.4, 41.8, 6.8] %
- I3_trim_tip_then_halve_after_w6E 48203: RELEASED_UNVERIFIED; geometry OK; errors ['2.8', '0.3'] mm; mass [48.4, 45.8, 4.9] %
- I3_trim_tip_then_halve_after_w6E 48204: RELEASED_UNVERIFIED; geometry OK; errors ['0.8', '0.2'] mm; mass [48.3, 45.1, 6.7] %
- I3_trim_tip_then_halve_before 48000: EVAL_FAILED_AFTER_METHOD_COMPLETE; geometry bad; errors ['7.1', '4.3'] mm; mass [53.8, 43.9, 2.3] %
- I3_trim_tip_then_halve_before 48001: RELEASED_UNVERIFIED; geometry bad; errors ['1.8', '10.9'] mm; mass [48.4, 41.7, 5.2, 4.6] %
- I3_trim_tip_then_halve_before 48002: OK; geometry OK; errors ['0.6', '3.3'] mm; mass [55.1, 41.2, 3.7] %
- I3_trim_tip_then_halve_before 48003: RELEASED_UNVERIFIED; geometry bad; errors ['8.1', '12.7'] mm; mass [51.5, 46.6, 1.9] %
- I3_trim_tip_then_halve_before 48004: SUPPORT_NOT_ESTABLISHED; geometry bad; errors ['6.5', '-'] mm; mass [97.5, 2.5] %
- I3_trim_tip_then_halve_before 48200: OK; geometry OK; errors ['0.6', '5.9'] mm; mass [63.7, 32.9, 3.0] %
- I3_trim_tip_then_halve_before 48201: EVAL_FAILED_AFTER_METHOD_COMPLETE; geometry bad; errors ['5.1', '3.8'] mm; mass [55.0, 42.6, 2.4] %
- I3_trim_tip_then_halve_before 48202: RECOVER_RETRACT_PATH_BLOCKED; geometry bad; errors ['0.6', '-'] mm; mass [96.4, 3.6] %
- I3_trim_tip_then_halve_before 48203: RELEASED_UNVERIFIED; geometry bad; errors ['0.5', '8.8'] mm; mass [46.5, 42.1, 6.9, 3.5] %
- I3_trim_tip_then_halve_before 48204: EVAL_FAILED_AFTER_METHOD_COMPLETE; geometry bad; errors ['6.9', '4.2'] mm; mass [59.2, 38.4, 2.1] %

## Round-1 AG I1 decisions replayed (no GPT; v4_w5 replay tool @37b3c4f) on dev 48100-48106, v4_w2 code

| label | suite | kind | r1 seed | r1 result | dev seed | replay result | pieces | literal replay diverged | cut err mm | verifies | recov |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v4_w2 | S3 | I1_three_pieces | 72100 | OK | 48100 | RELEASED_UNVERIFIED | 2/3 | step 6: step 5 verify decision False != trace True | 1.2 | 3 | 0 |
| v4_w2 | S3 | I1_three_pieces | 72101 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48101 | OK | 3/3 | - | 1.1 0.4 | 3 | 0 |
| v4_w2 | S3 | I1_three_pieces | 72102 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48102 | OK | 3/3 | - | 0.7 3.9 | 2 | 0 |
| v4_w2 | S3 | I1_three_pieces | 72103 | OK | 48103 | OK | 3/3 | step 6: step 5 verify decision False != trace True | 1.0 2.0 | 3 | 0 |
| v4_w2 | S3 | I1_three_pieces | 72104 | OK | 48104 | OK | 3/3 | step 6: step 5 verify decision False != trace True | 0.6 3.1 | 4 | 0 |
| v4_w2 | S3 | I1_three_pieces | 72105 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48105 | FORBIDDEN_CONTACT | 2/3 | step 6: step 5 verify decision False != trace True | 1.2 5.7 | 2 | 1 |
| v4_w2 | S3 | I1_three_pieces | 72106 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48106 | OK | 3/3 | step 6: step 5 verify decision False != trace True | 1.0 0.4 | 4 | 0 |

| label | suite | kind | success |
|---|---|---|---|
| v4_w2 | S3 | I1_three_pieces | 5/7 |


v3-skill baseline replays of the same I1 traces by v4_w5 (other dev seeds, 48400+; not paired):

| label | suite | kind | r1 seed | r1 result | dev seed | replay result | pieces | literal replay diverged | cut err mm | verifies | recov |
| integ_6874743 | S3 | I1_three_pieces | 72106 | EVAL_FAILED_AFTER_METHOD_COMPLETE | 48423 | OK | 3/3 | - | 1.1 4.0 | 2 | 0 |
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
| label | suite | kind | success |
| integ_6874743 | S3 | I1_three_pieces | 1/1 |
| v3skills | S3 | I1_three_pieces | 4/10 |
