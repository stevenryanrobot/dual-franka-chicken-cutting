# Why DP-state misses the cut line (v4 A6 diagnosis)

Script: `scripts/v4_dp_state_diag.py` (offline, CPU; reads the v3 demos, v3 DP validation rollouts and v3 formal S1 results).
Output: `diag.json`, `dpstate_observability_en.png`. Nothing here is fed to any policy.

**Scene randomisation.** The meat is placed with a uniform shift of ±10 mm in x/y and a yaw of ±0.15 rad, drawn from the scene seed
(`FilletTissue`: `default_rng(seed).uniform(-.01,.01,2)`, then yaw). The diagnosis reconstructs the shift from the seed; checked
against the constructed simulator for seeds 70000, 70003, 20000, 30500 (exact match). The cut target is the plan centroid
(local long-axis y = 0) and the tolerance is 8 mm, so a policy that always cuts at the same *world* position fails whenever
|shift_y| ≳ 8 mm (20 % of scenes under the uniform prior).

## A. Normalisation (selected DP-state, V0 best@55k)
- 36 observation dims: no constant dim, no near-constant dim (span < 1e-3), no dim where validation demos leave the training min–max range.
- Actions: min–max over the training demos, exactly invertible. → the normalisation is correct; no leaking or constant dimension.

## B. Is the cut-line position observable for DP-state?
- At frame 0 the 36-d observation is identical across scenes (max std across 200 demos ≈ 0; the robots start from the same pose and
  nothing touches the meat yet). Cross-validated ridge R² of shift_y from the frame-0 observation: **−0.02** (no information).
- In the demonstrations R² jumps to 0.88 at frame 1 and 0.99 by frame 10 — but only because the *demonstrator* (the state machine
  with the top camera) issues camera-derived TCP targets from the first step, which then appear in the observation as the previous
  command and the tracked TCP pose. When DP-state itself acts there is no such source: its first action is a function of an
  observation that carries no placement information, and later observations only reflect its own actions.
- This is an information asymmetry between the demonstrator (camera) and the learner (proprioception + wrist force), not a
  training or normalisation problem. More demos, longer training or other horizons cannot add the missing information; only a
  sensor could (that is DP-image). We do not add privileged information.

## C. What the policies actually do (signed cut position vs placement shift)
| set | n | corr(cut position, shift_y) | slope | position errors > 8 mm | of those with \|shift_y\| > 6 mm |
|---|---:|---:|---:|---:|---:|
| DP-state, formal S1 (r1) | 29 | −0.94 | −1.05 | 7 | 7 |
| DP-state, validation (V0 best) | 20 | −0.87 | −0.84 | 1 | 1 |
| DP-image, formal S1 (r1) | 29 | 0.26 | 0.10 | 1 | 0 |
| SM, formal S1 (r1) | 29 | 0.24 | 0.06 | 0 | 0 |

- DP-state cuts at an (almost) fixed world position: slope ≈ −1 in local coordinates (residual std 2.2 mm). Every one of its 7 S1
  position failures is a scene whose meat was shifted by more than 6 mm. DP-image and the SM track the meat (slope ≈ 0).
- The round-1 S1 seeds happened to contain many large shifts (11 of 29 scenes with shift_y > +5 mm), against 1 position failure in 20
  validation scenes; the expected rate for a fixed-position cutter is set by the placement prior, not by the policy's training.

**Conclusion for the paper.** DP-state's cut-position failures are explained by the task design (vision-dependent target, no
camera in the DP-state observation), not by an under-tuned baseline. DP-state is kept as the "proprioception + force only"
ablation of the learned baseline; DP-image is the fair learned baseline for the cut-position requirement.
