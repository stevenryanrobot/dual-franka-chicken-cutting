# Deviations from PREREGISTRATION_r2 (round 2, tag v4-prereg-r2 = 8a8323f)

Each entry: what happened, which trials, what was done, why the preregistered methods / seeds / criteria are unchanged.

## R2-D1 — DP formal jobs interrupted by GPU out-of-memory (another user's process), restarted (2026-12-07, v4_w3)

- **What happened.** The round-2 DP jobs (`v4_dp_r2_DPstate`, `v4_dp_r2_DPimage`, `v4_dp_r2_DPimage_pert`; 4 processes each, clean
  worktree at the tag) share the RTX 4090 with another user's training (≈3 GB). Around 04:13–04:16 EST that user started a second
  GPU process (≈4 GB); total GPU memory reached the 24.5 GB limit and DP trials that were starting failed with
  `torch.AcceleratorError: CUDA error: out of memory` while loading the policy (`DPRunner(...)`), before any simulation step.
  - `v4_dp_r2_DPstate`: job exited 04:15 (exit 1).
  - `v4_dp_r2_DPimage_pert`: job exited 04:16 (exit 1); restarted by the boss at 04:17:25 (attempt 2), superseded by the restart below.
  - `v4_dp_r2_DPimage`: 21 S2 trials failed the same way between 04:13 and 04:15 (each left only a `.tmp` directory); the job itself
    was still running (the pool reports a failed task only when it reaches it in order) and would have exited.
- **Check.** No `result.json` in `evidence/v4/formal/*/DP*/` mentions an out-of-memory / CUDA error (grep, 04:17): every interrupted
  trial has no result, only a `.tmp` directory. Completed trials are untouched.
- **What was done.** 04:17:57: all three jobs restarted with the same frozen code (tag worktree `dfc_v4w3_formal`, 0 tracked changes)
  and the same command (`v3_jobs/jobs/v4_dp_r2_<method>.cmd`), only with fewer processes (DPstate 3, DPimage 4, DPimage_pert 3; boss's
  instruction 04:18) to leave GPU headroom. Per PREREGISTRATION §9 / r1 §8 the runner deletes each leftover `.tmp` and runs that trial from
  scratch (same scene, same sampler seed 0); finished trials are skipped. Trials in flight at the 04:17:5x kill (attempt 2 of DPimage_pert,
  and the running trials of the other two jobs) are handled the same way. Remaining at restart: DPstate S2 13, DPimage S2 21,
  DPimage_pert S2 19 (+ S3 9 each).
- **Why the protocol is unchanged.** Methods, checkpoints (sha256 in SELECTED.json), seeds, success criteria and evaluator are unchanged; no
  trial was selected or dropped by outcome — the interrupted trials had no outcome. Parallelism does not affect results (one trial per
  process, deterministic sampler). The runner has no OOM retry; it was not changed after the freeze — the mitigation is lower parallelism.
