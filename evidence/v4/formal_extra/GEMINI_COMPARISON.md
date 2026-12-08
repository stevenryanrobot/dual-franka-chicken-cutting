# Multi-Model S3 Comparison (Post-Round-2 Add-On)

Compares OpenAI **`gpt-6-astra`** (`evidence/v4/formal/S3/AG`) against Gemini tiers (**`gemini-4-hydrogen`** `medium` thinking and **`gemini-3.5-flash-lite`**) plus non-agentic **`SM`** / **`DP`** on identical frozen Round-2 MuJoCo physics (`tag v4-prereg-r2`).

- **Provenance boundary:** Runs in `evidence/v4/formal_extra/` are post-Round-2 comparisons and do not alter frozen Round-2 records in `evidence/v4/formal/`.

## 1. Overall & Per-Instruction Success

| Method / Model | Total Success | Wilson 95% CI | I1 (3 pcs) | I2 (1/3) | I3 (trim+halve) | All-Cut Med Err (mm) | I1+I2 Med Err (mm) | Illegal | Calls (med) | Planner API Lat (med s/ep) | Thought Tok | Total Cost (USD) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SM (Fixed State Machine) | **0/9** (0%) | [0%, 30%] | 0/3 | 0/3 | 0/3 | 15.85 (n=12) | 19.37 | 0 | – | – | 0 | – |
| DP-state | **1/9** (11%) | [2%, 43%] | 0/3 | 1/3 | 0/3 | 17.38 (n=11) | 21.16 | 0 | – | – | 0 | – |
| DP-image | **0/9** (0%) | [0%, 30%] | 0/3 | 0/3 | 0/3 | 15.82 (n=11) | 16.49 | 0 | – | – | 0 | – |
| gpt-6-astra (matched-9) | **6/9** (67%) | [35%, 88%] | 2/3 | 2/3 | 2/3 | 2.98 (n=13) | 1.16 | 0 | 13.00 | 27.10 | 0 | $2.2819 |
| gpt-6-astra (all-30) | **22/30** (73%) | [56%, 86%] | 7/10 | 9/10 | 6/10 | 2.18 (n=48) | 1.20 | 0 | 13.00 | 25.23 | 0 | $7.1577 |
| gemini_3.5_flash_lite (matched-9) | **6/9** (67%) | [35%, 88%] | 3/3 | 3/3 | 0/3 | 1.27 (n=9) | 1.27 | 5 | 8.00 | 14.31 | 0 | $0.0904 |
| gemini_4_hydrogen_medium (matched-9) | **6/9** (67%) | [35%, 88%] | 3/3 | 2/3 | 1/3 | 5.37 (n=15) | 1.73 | 0 | 13.00 | 46.19 | 7,234 | $0.7912 |

## 2. Per-Seed Outcomes (Matched 9 Seeds: `72110..72312`)

| Instruction | Seed | SM | DP-state | gpt-6-astra | Gemini runs |
|---|---|---|---|---|---|
| I1_three_pieces | `72110` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=157, cut_position_ok=False) | FAIL (METHOD_ABORTED) | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72111` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=107, cut_position_ok=False) | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72112` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=117, cut_position_ok=False) | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72210` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/2, extra_strips=0, broken_links=174, cut_position_ok=False) | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72211` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/2, extra_strips=0, broken_links=107, cut_position_ok=False) | FAIL (METHOD_ABORTED) | 3.5_flash_lite: PASS ; 4_hydrogen_medium: FAIL (RELEASED_UNVERIFIED) |
| I2_cut_at_third | `72212` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | PASS | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72310` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=139, cut_position_ok=False) | PASS | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) |
| I3_trim_tip_then_halve | `72311` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=128, cut_position_ok=False) | PASS | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72312` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=116, cut_position_ok=False) | FAIL (IndexError) | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) |

## 3. Tier Takeaways & Failure Modes

- **Equal headline success (6/9 = 67% each) across all three LLM tiers, vs 0/9 SM, 1/9 DP-state, 0/9 DP-image**, spanning a ~25x per-episode cost spread (`$0.010` Flash-Lite -> `$0.088` Hydrogen medium -> `$0.254` GPT-6-Astra).
- **`gemini-3.5-flash-lite` (fast / non-thinking):** Clean **6/6** on `I1` + `I2` (`cut_position` 0.33/0.67 and 0.3333), **0/3** on `I3` where all three attempts aligned at `0.25` (thick left end) instead of inferring the thin right end (`0.75`) from `meat_geometry` thickness, triggering alignment collisions (`PAUSED -> abort`). Also logged 5 rejected FSM skips (`OBSERVED -> align`) recovered cleanly by the validator.
- **`gemini-4-hydrogen` (`thinking_level="medium"`):** **0** illegal FSM choices, solved the `I3` thin-end thickness inference on **3/3** seeds (`0.75` then `0.377`–`0.380`), achieving `3/3` valid piece separation on `I3` (`1/3` within the 8.0 mm cut-position tolerance; `72310` and `72312` finished `cut_2` at `8.94 mm` and `8.83 mm`, `<1 mm` outside tolerance).
- **`gpt-6-astra` (Round-2 frontier baseline):** **0** illegal transitions and **2/3** on `I3` (`72310` cut 2 at `0.383` gave `0.82 mm` error vs `72312` hitting a frozen `vision_probe` `IndexError`), while losing 1 `I1` (`72110`) and 1 `I2` (`72211`) seed after 3 failed verify retries (`$0.47/ep`).
