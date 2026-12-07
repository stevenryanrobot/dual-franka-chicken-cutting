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

## R2-D2 — AG round 2 budget rules (user: "save credit, don't waste it"); fixed 2026-12-07 08:5x EST, BEFORE any AG round-2 call or result

- **When / state.** OpenAI credit was topped up by the user on 2026-12-07 morning. Before the first round-2 GPT request the boss paused
  the credit watchdog (job `v4_AG_R2`, 08:46). At the time these rules were fixed: 0 ledger lines tagged `formal_r2*`, no
  `evidence/v4/AG_FREEZE.json`, no AG / group-C trial directory under `evidence/v4/formal/`. The rules were therefore set without any
  knowledge of round-2 AG outcomes. Reason: budget only (user instruction, BOSS_BRIEF_v4 addendum 12-07 08:47).
- **Rules (replace the preregistered 3000-call cap as the operative limit; the 3000-call cap stays as a backstop in the planner).**
  1. Order unchanged: agent-side freeze check (3 development episodes, `validate_r2.py`) → S3 (30) → S2 (40) → S1 (29) → ablation C.
  2. **Ablation C reduced to the first 5 preregistered seeds of each scene** (seed index 0–4, i.e. 73010+100g … +4; 20 trials instead of
     40). Groups A and B keep all 10 seeds per scene in the main report; a second table compares A / B / C on the same 5 seeds per scene.
  3. **Hard budget: USD 20 for all round-2 GPT use** (freeze check + formal trials + retries), estimated from the ledger tokens of every
     `formal_r2*` request at the planner's verified gpt-6-astra prices (input $10 / cached input $1 / output $50 per 1M tokens; cache
     writes are not reported by the API and not included). A trial is started only if spent + reserve ≤ 20, where reserve = (running
     trials + 1) × the largest per-trial cost of that suite seen so far (round 1 maximum as the floor: S3 $0.93, S2/S1/C $0.34).
     Trials not started because of the budget are reported as **"not run (budget)"** — not failures, not in the denominator — and listed in
     `evidence/v4/formal/AG_R2_NOT_RUN_BUDGET.md`. Trials are taken in the preregistered rotation order, so N stays balanced across cells.
  4. **Pilot gate per suite:** the first 2 trials of each suite (rotation order) run first; the suite continues only if neither shows a
     systematic problem: API_ERROR or BUDGET_EXHAUSTED outcome, ≥ 3 failed request attempts in total, ILLEGAL_CHOICES (or ≥ 3 illegal
     choices in a trial), or more GPT calls than 3 × the round-1 median of the suite (S3 > 39; S2, S1, C > 30). Otherwise the run stops
     for diagnosis (infrastructure only; methods, prompts, seeds and criteria stay frozen). A failed task outcome by itself does not stop
     the run.
  5. No completed trial is rerun; no development / debugging GPT calls besides the 3 freeze episodes; one runner at a time (no duplicate
     trials in parallel); request retry rule unchanged (≤ 3 attempts per request).
  6. Model unchanged (gpt-6-astra); code = clean worktree at tag `v4-prereg-r2`. The scheduler `v4_ag/budget_run.py` (outside the
     repository) imports the tag's own `run_trial` functions from `scripts/v3_formal_skill.py` / `scripts/v3_ablation_run.py` and only
     changes which trials are started when; episodes, evaluator and output files are those of the tagged runners.
- **Credit running out mid-run** is handled as preregistered (probe; quota trials moved to `formal_api_error_quota/`, rerun later).

## R2-D3 — AG round 2 execution record (2026-12-07 08:50–10:45 EST; written by v4_finisher after the run)

- **No deviation from R2-D2 / PREREGISTRATION_r2 in how trials were run.** Freeze check (3 development episodes) → S3 30 → S2 40 → S1 29 →
  ablation C; every pilot gate passed; no trial was rerun; no extra GPT call. Ledger: 1159 requests tagged `formal_r2*`, 0 failed
  requests, estimated USD 18.67 (freeze check 46 requests / USD 0.98).
- **Credit / API errors.** 0 HTTP 429 quota events during the run, so no trial was moved to `formal_api_error_quota/` (the directory does
  not exist) and nothing was rerun. 0 API_ERROR trials, 0 illegal choices.
- **Not run (budget).** The budget stop (spent + 4 × reserve > USD 20) at 10:44:23 left 2 of the 20 planned group-C trials unstarted:
  `G/C/G_resist_high/seed_73214`, `G/C/G_offset/seed_73314` (rotation order; `formal/AG_R2_NOT_RUN_BUDGET.md`). Reported as
  "not run (budget)", not failures, not in n. Group C n = 18.
- **Exception inside the frozen method.** `S3/AG/I3_trim_tip_then_halve/seed_72312` ended with `failure_reason = IndexError`
  (`vision_probe` computed a percentile of an empty point set during `verify`, `error.txt`). This is method behaviour, not
  infrastructure: it is counted as a failure as recorded by the tagged runner (the oracle also reports 1 piece, i.e. not cut). The
  frozen code was not changed.
- **Reporting only.** `scripts/v4_aggregate.py` and `scripts/v3_ablation_summary.py` were changed after the run *only in labels*: group-C
  cells now say "n run of 5 planned (R2-D2); +m not run (budget)" instead of "in progress n/10". No count, criterion or trial changed.
