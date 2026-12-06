# Post-freeze dev runs with the round-2 candidate patch (NOT the frozen method, NOT used in round 1)

Code: frozen method 2c5e213 + `workers/v3/full/w1_work/round2_candidate_pad_clear.patch` (lift/clear the pad before the
next-cut observe; working tree at c0299305 with the patch applied, uncommitted). Development seeds only.

| run | result |
|---|---|
| `S3_I1_three_pieces_script_seed40300` | success (lines 1.3 / 2.4 mm, pieces .51/.36/.13) |
| `S3_I1_three_pieces_AG_seed40301_r3` | gpt-6-astra, success (1.0 / 1.1 mm) |
| `S3_I3_trim_tip_then_halve_AG_seed40301_r3` | gpt-6-astra, EVAL_FAILED_AFTER_METHOD_COMPLETE: second (default, null) line 14.2 mm off (without the patch, r2: 2.6 mm) |

Conclusion recorded in cut_w1_STATUS: the patch is not ready (changes the default-line estimate after a tip trim).
The scripted 40300 run had overwritten the frozen-method result in `../S3_I1_three_pieces_script_seed40300/`; that file
was restored from git (2c5e213) and the candidate result is kept here instead.
