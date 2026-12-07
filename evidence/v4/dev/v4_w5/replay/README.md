# v4_w5 scripted replay of round-1 GPT decisions (no GPT)
Tool: `scripts/v4_replay_trace.py` (branch v4/v4_w5). Each row = the skill sequence (+cut_position) GPT executed in a
round-1 formal AG trial, replayed on a DEVELOPMENT seed (48400+i) of the same S2 class / S3 instruction; literal while the
decision context matches, then the trace's per-cut intent (see script docstring). Evaluation = the v3 evaluator of the
code on PYTHONPATH (v3skills: main repo master 756abc8 = v3 skills, v3 I3 definition). `TABLE.md` = all labels.
Different scene than round 1 (formal seeds may not be run before the r2 tag), so a row is "same decisions, similar
scene", not a re-run of that trial. Truth (graph_truth_*) appears in result.json verify_log for offline analysis only.

## v3skills baseline (final 01:14): 11/17 OK. The 6 failures, attributed offline (verify_log truth / evaluator, analysis only):
| replay | failure | cause | owner |
|---|---|---|---|
| I2 72200@48413 | METHOD_ABORTED | verify false negative x3 (kerf 0.4/0.4/1.1 mm < 2.5, truth separated) -> 2 re-cuts made strips (5 fragments) | A1 v4_w1 |
| I2 72205@48414 | METHOD_ABORTED | verify false negative x3 (truth separated) | A1 v4_w1 |
| I1 72100@48404 | EVAL cut error | 2nd cut 11.3 mm off (1st 1.2 mm) = the I1 pattern | A2 v4_w2 |
| S2 shape_ood 71401@48410 | RECOVER_RETRACT_PATH_BLOCKED | TISSUE_SLIP, then knife blade against the pad | A4 v4_w6 |
| I3 72302@48408 | EVAL 2/3 pieces | TISSUE_SLIP+recover, tip piece 2.4 % < 3 % piece threshold (cut 0.8) | A3 v4_w2 (I3 definition) |
| I1 72106@48403 | METHOD_ABORTED | verify false negative x3 (kerf 0.8-0.9 mm, truth separated); earlier run with the old exhaustion rule in superseded_terminal_rule/ | A1 v4_w1 |

## v3skills set B (dev 48420–48436, final 02:07): 4/17 OK  -> v3skills total 15/34
| replay | failure | cause (offline) | owner |
|---|---|---|---|
| I1 72106@48423, I2 72200@48433, I2 72205@48434 | METHOD_ABORTED | verify false negative x3 each (kerf 0.3–1.8 mm, truth separated) | A1 |
| S2 stiffness_ood 71500@48436 | EVAL 1/2 pieces | verify FALSE POSITIVE: separated decided (kerf 9.6 mm, follow 0) but one piece (truth not separated) -> released | A1 (FP!) |
| I1 72100@48424, 72101@48420 | EVAL cut error | 2nd cut 8.3 / 11.4 mm off (1st 0.8 / 1.2) | A2 |
| I1 72102@48421 | FORBIDDEN_CONTACT | physics-step collision watchdog during the first cut (cut_position 0.333, pad re-placed on the left) | ? (A2 pad placement / unassigned) |
| S2 shape_ood 71400@48429, 71401@48430 | TISSUE_SLIP x3 | slip on every cut | A4 |
| I3 72301@48426 | RECOVER_RETRACT_PATH_BLOCKED | slip then blocked retract | A4 |
| I3 72300@48425, 72302@48428, 72304@48427 | EVAL 2/3 pieces | tip 2.2 / 2.0 / 2.5 % < 3 % at cut 0.8 (72300 also 1st cut 8.1 mm, 72304 2nd cut 10.9 mm) | A3 (+A2) |
Totals v3skills (34): OK 15; A1 FN 6, A1 FP 1, A2 cut error 3 (+1 within I3), A4 slip/recover 4, A3 tip mass 4, FORBIDDEN_CONTACT 1.
