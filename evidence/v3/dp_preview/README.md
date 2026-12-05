# v3 preview — Diffusion Policy baselines (DP-state / DP-image)

Preview only (BOSS_BRIEF_v3 "12-05 追加"): 29 demos, one run per scene, **not** a result.
Code: `src/dualcut/v3/dp/` (recorder, dataset, model, train, rollout), scripts `scripts/v3_dp_*.py`,
tests `tests/test_v3_dp.py`. Big data (demos 446 MB, checkpoints) in `~/Documents/chicken_cutting/data_v3/dp/` (not in git).

## Demos (`demos_manifest.json`)
SM = RulePlanner + SkillExecutor, vision rgbd, force control, `train_overrides(seed)` (knife_contact_always=1),
10 Hz: joints, TCP xyz+yaw, bias-compensated wrist forces, commanded TCP target (FK of `data.ctrl`),
`top` RGB + depth 128×128, skill/phase (analysis only). Kept only if SM COMPLETE and `evaluate(sim,'halves')` success.
- train seeds 20000–20029: 29/30 kept (20001: `RECOVER_RETRACT_PATH_BLOCKED`), 12338 frames; sim 31–81 s, wall 78–210 s (12 parallel processes).
- validation seeds 30000–30004: 5/5 kept, 1678 frames (checkpoint selection only).
End label: frames of the final `release` skill + a 1 s idle tail = 1.

## Models (`DPstate/`, `DPimage/`: config.json, train_log.csv, train_curve.png, summary.json)
CNN Diffusion Policy (Chi et al. 2023): 1D conditional U-Net (256/512/1024, FiLM), DDPM 100 steps
(squaredcos, ε-prediction) for training, DDIM 10 steps for inference, obs horizon 2, prediction 16, execute 8.
Obs (36-d): joints both arms, TCP xyz+yaw both, wrist forces both, previous command (xyz+yaw both).
DP-image adds `top` RGB+depth (128², random crop 116), ResNet18 with GroupNorm, **trained from scratch**.
Action (9-d): TCP targets xyz+yaw both arms + end flag, min-max normalised to [-1,1].
Checkpoint rule (fixed before training): EMA weights at the lowest validation denoising loss (fixed t/noise), ties → earlier.
- DP-state: 30k iters, batch 256, 28.0 min → selected iter 13000 (val 0.00288; val rises afterwards = overfitting).
- DP-image: 50k iters, batch 64, 45.4 min → selected iter 38000 (val 0.00259).

## Rollout
Same `Simulation(Config.load(**overrides))`; 10 Hz policy, 100 Hz linear interpolation, `right.servo(ref, rot_z(yaw))`,
`left.servo(ref, rot_z(yaw)@PAD_R)`, each tick = `SkillExecutor.tick()` (same physics, overload checks, `guard()`).
End: end flag > 0.5 on 3 consecutive steps, or 120 s. Watchdog = failure.

## Preview results (`evidence/v3/preview/DP*_P*/`)
| method | scene | success | ended | sim s | peak knife N | broken links | latency ms mean/p95 |
|---|---|---|---|---:|---:|---:|---|
| DP-state | P1_normal | no | end flag | 25.9 | 2.23 | 18 | 48.3 / 51.7* |
| DP-state | P2_slip | no | end flag | 21.6 | 2.14 | 9 | 47.3 / 50.9* |
| DP-image | P1_normal | no | end flag | 14.4 | 2.05 | 8 | 29.1 / 32.7 |
| DP-image | P2_slip | no | end flag | 13.6 | 3.96 | 0 | 28.9 / 33.5 |

\* measured while DP-image training shared the GPU. Idle-GPU benchmark (`latency_benchmark.json`, 200 calls,
not a re-run of episodes): DP-state 24.7 / 25.1 ms (40 Hz), DP-image 25.7 / 26.0 ms (39 Hz).

Failure modes (from `dp_log.json`): both policies reproduce the order of the demo (pad presses → knife aligns →
descends) but stop too early. DP-state: the knife only reaches about z = 0.142 m (demos 0.120 m), no sawing,
retracts after about 18 s, probe-like pad motion, end flag. Pad force about 0.1–0.7 N in P1 (demos 1 N).
DP-image: the end flag fires in the middle of the cut (P1 at 14 s, knife at z ≈ 0.141 m). In P2 it presses the pad
at 6–7 N and the knife never goes below z ≈ 0.19 m. The episode ended (13.6 s) before the slip push (t = 16.9 s),
so P2 did not test slip for DP-image. The DP-state P2 episode did include the push.

Note: `git_commit` in the preview result.json files is the HEAD at run time (c4d4ca4). The DP code was still uncommitted then. It is committed in the same commit as these results, without changes after the runs.
