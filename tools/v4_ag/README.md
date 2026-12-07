# v4_ag — AG round 2 (credit watchdog + runner)  (v4_w5)

The key is never printed or logged: scripts source `~/.config/openai.env` only inside the subshell that runs the probe /
runner; never run these with `bash -x`. Probes and logs record only time + `OK` / `429 <code>` / `ERR <type>`.

## One-liners
| what | command |
|---|---|
| **start** (boss, after tag `v4-prereg-r2`) | `bash ~/Documents/chicken_cutting/v3_jobs/launch.sh v4_AG_R2 'bash ~/Documents/chicken_cutting/v4_ag/credit_watchdog.sh'` |
| **stop** | `tmux kill-session -t job_v4_AG_R2` (runner children: `pkill -f 'v3_formal_skill.py .*--method AG --round 2'; pkill -f 'v3_ablation_run.py --round 2 --groups C'`); resume = the start command again (idempotent) |
| **progress** (probes, freeze decision, calls used / 3000, N per cell) | `bash ~/Documents/chicken_cutting/v4_ag/status.sh` |
| calls used only | `bash -c '. ~/Documents/chicken_cutting/v4_ag/lib.sh; r2_count'` |
| manual formal run (credit known OK, AG_FREEZE.json exists) | `bash ~/Documents/chicken_cutting/v4_ag/run_ag_r2.sh --suites "S3 S2 S1 C" --workers 4` |
| logs | `data_v4/credit_probe.log`, `data_v4/ag_r2_events.log`, `data_v4/ag_r2_runner.log`, `data_v4/ag_r2_validate.log`, `v3_jobs/logs/v4_AG_R2.log` |

## What the watchdog does (`credit_watchdog.sh`)
1. Every 10 min one tiny `gpt-6-astra` request (`probe.py`) → `data_v4/credit_probe.log`. Not in the GPT ledger / cap.
2. On `OK`: needs tag `v4-prereg-r2`; makes the clean detached worktree `~/Documents/chicken_cutting/wt_v4_ag_r2` at the tag.
3. **Agent-side freeze** (`validate_r2.py`, once): real GPT, `AG_PROMPT_VARIANT=r2`, dev seeds S3 I1 48590, S3 I3 48591,
   S2 push_occlusion_sync 48592 → `evidence/v4/AG_FREEZE.md/.json`. Rule: ≥2/3 success AND 0 illegal choices AND 0 API
   errors (every failed request attempt) → round 2 uses `r2`; else `v3` (switch off = v3 frozen agent, byte-identical,
   `tests/test_v4_prompt_variant.py`). Credit running out *during* validation (429 insufficient_quota /
   credit_balance_exhausted confirmed by a probe) voids the attempt (kept in `evidence/v4/dev/v4_w5/ag_freeze_void/`) and it
   is repeated later. If the frozen code has no r2 variant the decision is `v3` without episodes.
4. **Formal round 2** (`run_ag_r2.sh`): v4_w7 runners at the tag with `--round 2`, suites S3 → S2 → S1 → ablation C,
   seed rotation inside each suite, 4 sim processes (C ≤ 6). Output `evidence/v4/formal/<S>/AG/…`, `evidence/v4/formal/G/C/…`,
   videos `data_v4/formal_videos/…`. Ledger tags `formal_r2/…` (runners) and `formal_r2_validate/…` (freeze).
5. **Cap 3000** ledger lines tagged `formal_r2*` (validation + trials + retries): enforced per request by the planner
   (`AG_BUDGET_TAG_PREFIX=formal_r2 AG_BUDGET_LIMIT=3000` → `BUDGET_EXHAUSTED`) and before each suite; then no new
   trials, remaining ones listed in `evidence/v4/formal/AG_R2_BUDGET_EXHAUSTED.md`.
6. **Credit runs out mid-run**: first API_ERROR trial → probe; quota → runner process group killed at once, quota
   trials moved to `evidence/v4/formal_api_error_quota/` (+ videos, kept; `move_api_error_quota_r2.py`), back to step 1,
   same seeds rerun later. Probe OK → genuine API error, the trial stays a failure (`data_v4/ag_r2_genuine_api_errors.txt`).
7. All suites finished (or cap) → `v3_jobs/state/v4_AG_R2.done` + `v4_ag/on_ag_done.sh` (boss's hook), exit 0.

## Dry run (no API call, no simulation, no trial results; scratch only)
`AG_DRYRUN=1 AG_MOCK_PROBE=<file of probe lines> PROBE_INTERVAL=1 AG_EVID/AG_DATA/AG_STATE/AG_LEDGER/AG_HOOK=<scratch>
AG_VALIDATE_CMD=<stub> AG_RUNNER_CMD=<stub>` — done 2026-12-07 00:24 (v4_w5 STATUS: quota during validation → void →
retry; quota mid-run → runner killed, back to probing; genuine API error kept; cap → report + hook; rerun after done = no-op).
