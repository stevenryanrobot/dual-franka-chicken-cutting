# Dual-Franka Chicken Cutting (simulation)

Two Franka Panda arms cut a simulated chicken breast: the right arm carries a knife, the left arm holds the meat with a support pad. An LLM planner (OpenAI GPT) chooses one skill at a time; vision–force skills run locally in closed loop. The project compares this agentic pipeline with a fixed state machine and with end-to-end Diffusion Policies.

Course project for *Robotic Manipulation* (Duke University, Fall 2026). Everything here is simulation (MuJoCo, with an Isaac Sim port); the tissue parameters are synthetic and not calibrated on real meat.

## What is in the repository

| Path | Content |
|---|---|
| `src/dualcut/` | Scene, tissue model (`fillet_tissue.py`), perception (`vision.py`), skills and control (`skills.py`, `control.py`), planner (`agent.py`) |
| `src/dualcut/v3/` | Experiment code: scenarios, unified evaluator, GPT planner loop, Diffusion Policy baselines, force-feedback ablation |
| `isaac/` | Isaac Sim 5.1 port of the same skill sequence |
| `scripts/` | Setup, experiments, figures and videos |
| `evidence/v3/`, `evidence/v4/` | Preregistrations, per-trial results, aggregates and deviations for round 1 and round 2 |
| `tests/` | Unit and regression tests |
| `README_CN.md`, `docs/` | Original notes and technical plan (Chinese) |

## Method in brief

- **Tissue**: a tetrahedral mesh (334 nodes, 2121 edges) whose edges are damageable spring links with fibre anisotropy. Only links swept by the blade accumulate damage and break; separation is judged on the graph of unbroken links.
- **Perception**: markerless RGB-D. Colour and height segmentation, PCA long axis, cut line across it. A drag probe checks separation: the pad pulls one half and the camera checks that the other half stays and a gap opens.
- **Skills**: observe, stabilize, align, cut, retract, verify, release, recover, abort. The knife feed is force-controlled (admittance on the wrist force); watchdogs stop the trial on overload.
- **Planner**: at each skill boundary the LLM receives a non-privileged state summary and must answer with one strict-schema tool call (`skill`, `cut_position`). It never sends motion commands.
- **Baselines**: a state machine over the same skills; Diffusion Policy with state input and with image + state input, trained on 200 state-machine demonstrations.

## Install and run

Linux with Python 3.12 is recommended. MuJoCo runs on CPU; rendering needs EGL, GLFW or OSMesa.

```bash
bash scripts/setup_linux.sh
source .venv/bin/activate
dualcut doctor
python scripts/make_video_v2.py --out demo.mp4
```

The GPT planner needs `OPENAI_API_KEY` in the environment. No key is stored in this repository.

## Experiments and results

Scenes, seeds, success criteria and the frozen code were preregistered before the formal runs:

- Round 1: `evidence/v3/PREREGISTRATION.md`, results in `evidence/v3/RESULTS_v3.md`, deviations in `evidence/v3/DEVIATIONS.md` (git tag `v3-prereg-r1`).
- Round 2: `evidence/v4/PREREGISTRATION_r2.md`, results in `evidence/v4/RESULTS_v4.md`, deviations in `evidence/v4/DEVIATIONS_r2.md` (git tag `v4-prereg-r2`).

Failed trials are kept, and results superseded by a later round stay in the repository.

Commit hashes recorded inside result files are the original development hashes. Each commit message here ends with an `Original-commit:` line, so a recorded hash can be found with `git log --all --grep <hash>`.

## Third-party assets

The Franka Panda model comes from MuJoCo Menagerie (Apache-2.0) and the knife mesh from RoboCasa / Objaverse (CC BY 4.0). See `THIRD_PARTY_NOTICES.md`.
