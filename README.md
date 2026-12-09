# Dual-Franka Chicken Cutting (simulation)

Two Franka Panda arms cut a simulated chicken breast: the right arm carries a knife, the left arm holds the meat with a support pad. An LLM task planner (OpenAI GPT via `agentic.py`, or Google Gemini via `gemini_agentic.py`) chooses one skill at a time; vision–force skills run locally in closed loop. The project compares this agentic pipeline with a fixed state machine (`SM`) and with end-to-end Diffusion Policies (`DP-state`, `DP-image`).

Course project for *Robotic Manipulation* (Duke University, Fall 2026). Everything here is simulation (MuJoCo, with an Isaac Sim port); the tissue parameters are synthetic and not calibrated on real meat.

## What is in the repository

| Path | Content |
|---|---|
| `src/dualcut/` | Scene, tissue model (`fillet_tissue.py`), perception (`vision.py`), skills and control (`skills.py`, `control.py`), base planner (`agent.py`) |
| `src/dualcut/v3/` | Experiment code: scenarios, unified evaluator, OpenAI GPT planner loop (`agentic.py`), Gemini Interactions planner loop (`gemini_agentic.py`), Diffusion Policy baselines, force-feedback ablation |
| `isaac/` | Isaac Sim 5.1 port of the same skill sequence |
| `scripts/` | Setup, experiments, aggregation (`v4_aggregate.py`, `v4_gemini_compare.py`), figures and videos |
| `evidence/v3/`, `evidence/v4/` | Preregistrations, frozen formal results (`formal/`), aggregates (`aggregate/`), deviations, and the post-Round-2 multi-model `S3` comparison (`formal_extra/`) |
| `tests/` | Unit, physics, protocol, and regression tests |
| `README_CN.md`, `docs/` | Foundational notes and technical plan (Chinese) |

## Method in brief

- **Tissue**: a tetrahedral mesh (334 nodes, 2121 edges) whose edges are damageable spring links with fibre anisotropy. Only links swept by the blade accumulate damage and break; separation is judged on the graph of unbroken links.
- **Perception**: markerless RGB-D. Colour and height segmentation, PCA long axis, cut line across it. A drag probe checks separation: the pad pulls one half and the camera checks that the other half stays and a gap opens.
- **Skills**: `observe`, `stabilize`, `align`, `cut`, `retract`, `verify`, `release`, `recover`, `abort`. The knife feed is force-controlled (admittance on the wrist force); watchdogs stop the trial on overload.
- **Planner**: at each skill boundary the LLM receives a non-privileged state summary and must answer with one strict-schema tool call (`skill`, `cut_position`). Both OpenAI Responses (`GPTPlannerV3`) and stateful Gemini Interactions (`GeminiPlannerV3`) share the identical prompt, state machine, validator, and physics environment; the LLM never sends motion commands.
- **Baselines**: `SM` (fixed state machine cutting once through center) and Diffusion Policies (`DP-state`, `DP-image`) trained locally on 200 state-machine halving demonstrations. Neither `SM` nor `DP` reads language instructions.

## Install and run

Linux with Python 3.12 is recommended. MuJoCo runs on CPU; rendering needs EGL, GLFW or OSMesa.

```bash
bash scripts/setup_linux.sh
source .venv/bin/activate
dualcut doctor
python scripts/make_video_v2.py --out demo.mp4
```

API keys live only in environment variables or a local ignored `~/.env` (see `.env.example`):

- OpenAI GPT planner: `OPENAI_API_KEY` (and `OPENAI_MODEL`).
- Gemini planner / S3 comparison: `GEMINI_API_KEY` (`GEMINI_MODEL`, `GEMINI_THINKING_LEVEL`).

```bash
# Regenerate the S3 3-tier comparison report & chart offline from saved evidence JSONs:
python scripts/v4_gemini_compare.py --report-only
```

## Experiments and results

### 1. Preregistered Round 1 & Round 2 (`v3-prereg-r1`, `v4-prereg-r2`)

Scenes, seeds, success criteria, and frozen skill/planner code (`src/dualcut/v3/agentic.py`) were preregistered before formal runs:

- Round 1: `evidence/v3/PREREGISTRATION.md`, results in `evidence/v3/RESULTS_v3.md`, deviations in `evidence/v3/DEVIATIONS.md` (git tag `v3-prereg-r1`).
- Round 2: `evidence/v4/PREREGISTRATION_r2.md`, results in [`evidence/v4/RESULTS_v4.md`](evidence/v4/RESULTS_v4.md), auto-aggregated tables in [`evidence/v4/aggregate/summary.md`](evidence/v4/aggregate/summary.md), deviations in `evidence/v4/DEVIATIONS_r2.md` (git tag `v4-prereg-r2`, 509 formal trials under `evidence/v4/formal/`).

| Suite (Round 2) | `SM` (rule) | `DP-state` | `DP-image` | `AG` (`gpt-6-astra`) | Summary |
|---|---|---|---|---|---|
| **S1** Nominal halving | **29/29** | 22/29 | 28/29 | **29/29** | Identical skill sequence for `SM` & `AG` |
| **S2** OOD / slips / occlusion | **37/40** | 12/40 | 18/40 | **37/40** | Robustness comes from shared skill + recover layer |
| **S3** Novel instructions (`I1`–`I3`) | 0/9 *(ctrl)* | 1/9 *(ctrl)* | 0/9 *(ctrl)* | **22/30** (73%) | Only suite where LLM instruction planning matters |
| **Ablation G** Force admittance | Fixed feed `A`: 33/40 | Admittance `B`: 39/40 | — | Admittance + GPT `C`: 18/18 *(+2 budget)* | Force admittance eliminates high-resistance overloads |

### 2. Multi-Tier `S3` LLM Comparison (Post-Round-2 Add-On)

To address Section 10 Limitation #1 of `RESULTS_v4.md` (single-model `AG`), we evaluated two additional Google Gemini tiers on **all 30** identical frozen Round-2 `S3` seeds (`72110..72319`: `I1` three equal pieces, `I2` cut at 1/3, `I3` trim 1/4 from thin end then halve remainder) in [`evidence/v4/formal_extra/GEMINI_COMPARISON.md`](evidence/v4/formal_extra/GEMINI_COMPARISON.md):

| Method / Model | Total Success | Wilson 95% CI | `I1` (3 pcs) | `I2` (1/3) | `I3` (trim+halve) | `I1+I2` Med Err | Illegal | Thought Tok | Total Cost | Cost / Ep |
|---|---|---|---|---|---|---|---|---|---|---|
| `SM` *(matched-9 control)* | **0/9** (0%) | [0%, 30%] | 0/3 | 0/3 | 0/3 | 19.37 mm | 0 | 0 | $0 (local) | $0 |
| `DP-state` *(matched-9 control)* | **1/9** (11%) | [2%, 43%] | 0/3 | 1/3 | 0/3 | 21.16 mm | 0 | 0 | $0 (local) | $0 |
| `DP-image` *(matched-9 control)* | **0/9** (0%) | [0%, 30%] | 0/3 | 0/3 | 0/3 | 16.49 mm | 0 | 0 | $0 (local) | $0 |
| `gemini-3.5-flash-lite` (`thinking=none`) | **19/30** (63%) | [46%, 78%] | 9/10 | **10/10** | 0/10 | 1.22 mm | 16 *(rec.)* | 0 | **$0.3877** | $0.0129 |
| `gemini-4-hydrogen` (`thinking=medium`) | **24/30** (80%) | [63%, 90%] | **9/10** | 9/10 | **6/10** | 1.22 mm | **0** | 26,570 | **$2.4758** | $0.0825 |
| `gpt-6-astra` *(frozen Round-2 `AG`)* | **22/30** (73%) | [56%, 86%] | 7/10 | 9/10 | **6/10** | 1.20 mm | **0** | 0 | $7.1577 | $0.2386 |

*Note on `SM`/`DP`: per `evidence/v4/PREREGISTRATION_r2.md` §3.1, non-language baselines (`SM`, `DP-state`, `DP-image`) do not read text instructions and were preregistered only on the first 3 seeds per instruction (`9` seeds) as empirical negative controls.*

![Dual-Franka Chicken Cutting S3: 3-Tier LLM Planner vs Baselines](evidence/v4/formal_extra/s3_3tier_comparison.png)

- **Fast non-thinking tier (`gemini-3.5-flash-lite`, $0.013/ep):** Excels on direct fractional cutting (`19/20` across `I1`+`I2` at ~18.5× lower cost than `gpt-6-astra`), but fails `0/10` on `I3` where conditional geometry reasoning over thin-end thickness (`0.75` vs `0.25`) is required.
- **Balanced reasoning tier (`gemini-4-hydrogen`, `medium`, $0.083/ep):** Achieves the highest `S3` success (**24/30 = 80%**) with `0` illegal transitions and `0` runtime crashes at ~2.9× lower cost than `gpt-6-astra`, matching `gpt-6-astra` on `I3` (`6/10`) and leading on `I1` (`9/10` vs `7/10`).
- **Provenance:** Frozen `evidence/v4/formal/` and `src/dualcut/v3/agentic.py` are completely untouched; all failed trials remain recorded. Full per-seed outcomes, token/cache statistics, and failure modes are in [`evidence/v4/formal_extra/GEMINI_COMPARISON.md`](evidence/v4/formal_extra/GEMINI_COMPARISON.md).

Commit hashes recorded inside result files are the original development hashes. Each imported commit message ends with an `Original-commit:` line, so a recorded hash can be found with `git log --all --grep <hash>`.

## Third-party assets

The Franka Panda model comes from MuJoCo Menagerie (Apache-2.0) and the knife mesh from RoboCasa / Objaverse (CC BY 4.0). See `THIRD_PARTY_NOTICES.md`.
