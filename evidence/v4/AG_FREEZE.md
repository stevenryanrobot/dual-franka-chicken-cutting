# AG agent-side freeze (round 2)

- time: 2026-12-07 08:56:20
- code: `8a8323fe470ca95a7e7e2c66f87b68a6f32296e1` (tag v4-prereg-r2 worktree), model gpt-6-astra, AG_PROMPT_VARIANT=r2
- rule (preregistered): >= 2 of 3 succeed AND 0 illegal choices AND 0 API errors -> r2; else v3 (AG_PROMPT_VARIANT off)
- **decision: round-2 AG uses `r2`** — 2/3 succeeded, 0 illegal choices, 0 API errors -> r2 adopted
- validator: `v4_ag/validate_r2.py` sha256 `75c96fb1f17f61e6…`; episodes in `evidence/v4/dev/v4_w5/ag_freeze/` (development seeds 48590–48592)

| episode | success | failure_reason | pieces | GPT calls | illegal | API errors | cost USD (est.) |
|---|---|---|---|---|---|---|---|
| S3/I1_three_pieces/seed_48590 | False | METHOD_ABORTED | 3/3 | 23 | 0 | 0 | 0.580 |
| S3/I3_trim_tip_then_halve/seed_48591 | True | None | 3/3 | 13 | 0 | 0 | 0.255 |
| S2/push_occlusion_sync/seed_48592 | True | None | 2/2 | 10 | 0 | 0 | 0.149 |
