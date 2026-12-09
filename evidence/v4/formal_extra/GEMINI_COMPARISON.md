# Multi-Model S3 Comparison (Post-Round-2 Add-On)

Compares OpenAI **`gpt-6-astra`** (`evidence/v4/formal/S3/AG`) against Gemini tiers (**`gemini-4-hydrogen`** `medium` thinking and **`gemini-3.5-flash-lite`**) plus non-agentic **`SM`** / **`DP`** baselines on identical frozen Round-2 MuJoCo physics (`tag v4-prereg-r2`).

- **Provenance boundary:** Runs in `evidence/v4/formal_extra/` are post-Round-2 comparisons addressing Section 10 Limitation #1 of `evidence/v4/RESULTS_v4.md` (single-model `AG`), and do not alter frozen Round-2 records in `evidence/v4/formal/`.
- **Why `SM`, `DP-state`, and `DP-image` use `matched-9` (`72110..72112`, `72210..72212`, `72310..72312`):** Per `evidence/v4/PREREGISTRATION_r2.md` §3.1, these non-language baselines cannot read text instructions (always cutting once near center) and were preregistered on 3 seeds per instruction purely as negative controls (`0/9`, `1/9`, `0/9`), whereas `AG` ran all 30 seeds (`72110..72319`).

![Dual-Franka Chicken Cutting S3: 3-Tier LLM Planner vs Baselines](s3_3tier_comparison.png)

## 1. Overall & Per-Instruction Success

| Method / Model | Total Success | Wilson 95% CI | I1 (3 pcs) | I2 (1/3) | I3 (trim+halve) | All-Cut Med Err (mm) | I1+I2 Med Err (mm) | Illegal | Calls (med) | Planner API Lat (med s/ep) | Thought Tok | Total Cost (USD) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| SM (Fixed State Machine) | **0/9** (0%) | [0%, 30%] | 0/3 | 0/3 | 0/3 | 15.85 (n=12) | 19.37 | 0 | – | – | 0 | – |
| DP-state | **1/9** (11%) | [2%, 43%] | 0/3 | 1/3 | 0/3 | 17.38 (n=11) | 21.16 | 0 | – | – | 0 | – |
| DP-image | **0/9** (0%) | [0%, 30%] | 0/3 | 0/3 | 0/3 | 15.82 (n=11) | 16.49 | 0 | – | – | 0 | – |
| gpt-6-astra (matched-9) | **6/9** (67%) | [35%, 88%] | 2/3 | 2/3 | 2/3 | 2.98 (n=13) | 1.16 | 0 | 13.00 | 27.10 | 0 | $2.2819 |
| gpt-6-astra (all-30) | **22/30** (73%) | [56%, 86%] | 7/10 | 9/10 | 6/10 | 2.18 (n=48) | 1.20 | 0 | 13.00 | 25.23 | 0 | $7.1577 |
| gemini_3.5_flash_lite (matched-9) | **6/9** (67%) | [35%, 88%] | 3/3 | 3/3 | 0/3 | 1.27 (n=9) | 1.27 | 5 | 8.00 | 14.31 | 0 | $0.0904 |
| gemini_3.5_flash_lite (all-30) | **19/30** (63%) | [46%, 78%] | 9/10 | 10/10 | 0/10 | 1.26 (n=32) | 1.22 | 16 | 10.50 | 19.49 | 0 | $0.3877 |
| gemini_4_hydrogen_medium (matched-9) | **6/9** (67%) | [35%, 88%] | 3/3 | 2/3 | 1/3 | 5.37 (n=15) | 1.73 | 0 | 13.00 | 46.19 | 7,234 | $0.7912 |
| gemini_4_hydrogen_medium (all-30) | **24/30** (80%) | [63%, 90%] | 9/10 | 9/10 | 6/10 | 3.32 (n=50) | 1.22 | 0 | 13.00 | 53.61 | 26,570 | $2.4758 |

## 2. Per-Seed Outcomes (All 30 Seeds: `72110..72319`)

| Instruction | Seed | SM | DP-state | gpt-6-astra | Gemini runs |
|---|---|---|---|---|---|
| I1_three_pieces | `72110` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=157, cut_position_ok=False) | FAIL (METHOD_ABORTED) | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72111` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=107, cut_position_ok=False) | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72112` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=117, cut_position_ok=False) | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72113` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72114` | – | – | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | 3.5_flash_lite: PASS ; 4_hydrogen_medium: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) |
| I1_three_pieces | `72115` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72116` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72117` | – | – | PASS | 3.5_flash_lite: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72118` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I1_three_pieces | `72119` | – | – | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72210` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/2, extra_strips=0, broken_links=174, cut_position_ok=False) | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72211` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/2, extra_strips=0, broken_links=107, cut_position_ok=False) | FAIL (METHOD_ABORTED) | 3.5_flash_lite: PASS ; 4_hydrogen_medium: FAIL (RELEASED_UNVERIFIED) |
| I2_cut_at_third | `72212` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | PASS | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72213` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72214` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72215` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72216` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72217` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72218` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I2_cut_at_third | `72219` | – | – | PASS | 3.5_flash_lite: PASS ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72310` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=139, cut_position_ok=False) | PASS | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) |
| I3_trim_tip_then_halve | `72311` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=128, cut_position_ok=False) | PASS | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72312` | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | FAIL (END_FLAG: valid_pieces=2/3, extra_strips=0, broken_links=116, cut_position_ok=False) | FAIL (IndexError) | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) |
| I3_trim_tip_then_halve | `72313` | – | – | PASS | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72314` | – | – | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72315` | – | – | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | 3.5_flash_lite: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) ; 4_hydrogen_medium: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) |
| I3_trim_tip_then_halve | `72316` | – | – | PASS | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72317` | – | – | PASS | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72318` | – | – | PASS | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: PASS |
| I3_trim_tip_then_halve | `72319` | – | – | FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) | 3.5_flash_lite: FAIL (PLAN_FAILED) ; 4_hydrogen_medium: FAIL (EVAL_FAILED_AFTER_METHOD_COMPLETE) |

## 3. Tier Takeaways & Failure Modes

- **Full-suite `S3` separation (`n=30`):** `gemini-4-hydrogen` (`medium`) achieves the highest overall success at **24/30 (80.0%)** for **$2.48** (`$0.083/ep`), vs **`gpt-6-astra` 22/30 (73.3%)** at **$7.16** (`$0.239/ep`, ~2.9x costlier), vs **`gemini-3.5-flash-lite` 19/30 (63.3%)** at **$0.39** (`$0.013/ep`, ~18.5x cheaper than GPT-6-Astra). Non-agentic baselines scored 0/9 (`SM`, `DP-image`) and 1/9 (`DP-state`) on `matched-9`.
- **`gemini-3.5-flash-lite` (fast / non-thinking):** Strong on explicit fractions (**9/10** `I1`, **10/10** `I2`), but **0/10** on `I3` (trimmed-tip + halve): 9/10 aligned at `0.25` (thick left end) instead of inferring the thin right end (`0.75`), colliding during alignment (`PLAN_FAILED`); the 10th (`72315`) corrected `0.75` after a `stabilize` rejection, then passed `cut_position=null` for cut #2 (`9.9 mm` off). Logged 16 rejected FSM transitions recovered cleanly.
- **`gemini-4-hydrogen` (`thinking_level="medium"`):** **0** illegal transitions and **0** tool/runtime crashes; **9/10** `I1`, **9/10** `I2`, **6/10** `I3`, using explicit chain-of-thought over `meat_geometry` thickness and `perception_r2` piece fractions (`0.75` then `~0.38`). Five `I1`/`I3` misses were minor placement tolerance overruns (`EVAL_FAILED_AFTER_METHOD_COMPLETE`, typically ~`8.5–12 mm` vs `8.0 mm` tol) and one `I2` seed (`72211`) exited via `RELEASED_UNVERIFIED`.
- **`gpt-6-astra` (Round-2 frontier baseline):** **7/10** `I1`, **9/10** `I2`, **6/10** `I3` (**0** illegal choices), losing `72110` and `72211` to verify aborts and `72312` to an uncaught frozen `vision_probe` `IndexError`.

## 4. Token, Cache & Cost Breakdown (`all-30`)

| Model | Calls | Input Tok | Cached Tok | Cache Hit | Output Tok | Thought Tok | Total Cost (USD) | Cost / Episode |
|---|---|---|---|---|---|---|---|---|
| gemini_3.5_flash_lite (all-30) | 318 | 2,617,359 | 1,592,045 | 60.8% | 12,938 | 0 | $0.3877 | $0.0129 |
| gemini_4_hydrogen_medium (all-30) | 370 | 3,263,196 | 2,033,953 | 62.3% | 17,012 | 26,570 | $2.4758 | $0.0825 |
| gpt-6-astra (all-30) | 382 | 2,799,302 | 2,416,435 | 86.3% | 18,251 | 0 | $7.1577 | $0.2386 |

## 5. Reproducibility

```bash
# Regenerate this report and figure strictly from saved evidence JSONs (no API calls):
python scripts/v4_gemini_compare.py --report-only

# Run full 30-seed S3 evaluation with Gemini (skips completed seeds; atomic .tmp writes):
export GEMINI_API_KEY=...
python scripts/v4_gemini_compare.py --model gemini-3.5-flash-lite --thinking-level none --seeds-mode all30 --max-usd 0.80
python scripts/v4_gemini_compare.py --model gemini-4-hydrogen --thinking-level medium --seeds-mode all30 --max-usd 3.80
```

- Simulation MP4 videos generated during these runs are written outside Git under `~/Documents/chicken_cutting/data_v4/formal_videos_extra/`.
