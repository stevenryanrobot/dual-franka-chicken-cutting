#!/usr/bin/env bash
# OpenAI credit watchdog for AG round 2 (register as a job; resumable: every step is idempotent).
#   bash ~/Documents/chicken_cutting/v3_jobs/launch.sh v4_AG_R2 'bash ~/Documents/chicken_cutting/v4_ag/credit_watchdog.sh'
# Loop: probe (1 tiny gpt-6-astra request, every PROBE_INTERVAL=600 s; "time OK|429 code" -> data_v4/credit_probe.log, no key)
#   OK -> (1) agent-side freeze validation (validate_r2.py, 3 dev episodes, real GPT, tag v4-prereg-r2, AG_PROMPT_VARIANT=r2)
#             unless evidence/v4/AG_FREEZE.json exists -> decision r2|v3
#         (2) run_ag_r2.sh (S3 -> S2 -> S1 -> C, cap 3000 formal_r2* calls)
#         exit 75 of either (credit ran out again) -> back to probing; all finished / cap reached ->
#         v3_jobs/state/v4_AG_R2.done + v4_ag/on_ag_done.sh, exit 0.
# Dry run (no API, no simulation): see README.md "dry run" (AG_DRYRUN=1 + AG_MOCK_PROBE + stub commands + scratch paths).
set -u
. "$(dirname "$0")/lib.sh"
ERRS=0
finish(){ date '+%F %T' > "$AG_STATE/v4_AG_R2.done"; ev "watchdog: AG round 2 finished ($1); r2_calls=$(r2_count)/$AG_CAP; calling $AG_HOOK"
          [ -x "$AG_HOOK" ] && bash "$AG_HOOK"; exit 0; }
nap(){ sleep "${1:-$PROBE_INTERVAL}"; }
validate(){
  if [ -n "${AG_VALIDATE_CMD:-}" ]; then $AG_VALIDATE_CMD; return $?; fi
  ( cd "$AG_WT" && set -a && . "$HOME/.config/openai.env" && set +a
    export OPENAI_MODEL=gpt-6-astra AG_PROMPT_VARIANT=r2 AG_BUDGET_TAG_PREFIX=$AG_PREFIX AG_BUDGET_LIMIT=$AG_CAP \
           DUALCUT_GPT_LEDGER=$AG_LEDGER MUJOCO_GL=egl PYTHONUNBUFFERED=1 PYTHONPATH=$AG_WT/src AG_EVID AG_DATA
    exec systemd-run --user --scope -q -p MemoryMax=30G "$PY" "$AG/validate_r2.py" ) >> "$AG_DATA/ag_r2_validate.log" 2>&1
}
ev "watchdog: start (interval ${PROBE_INTERVAL}s, tag $AG_TAG, suites '$AG_SUITES', cap $AG_CAP, r2_calls=$(r2_count))"
while true; do
  [ -f "$AG_STATE/v4_AG_R2.done" ] && { ev "watchdog: v4_AG_R2.done already exists; nothing to do"; exit 0; }
  p=$(probe watchdog)
  if [ "$p" != OK ]; then nap; continue; fi
  ev "watchdog: credit available (probe OK)"
  ensure_wt || { ev "watchdog: credit OK but $AG_TAG / worktree not ready; waiting"; nap; continue; }
  if [ ! -f "$AG_EVID/AG_FREEZE.json" ]; then
    ev "watchdog: agent-side freeze validation (3 dev episodes, AG_PROMPT_VARIANT=r2)"
    validate; rc=$?
    case $rc in
      0) ev "watchdog: freeze decision: $("$PY" -c "import json,sys;d=json.load(open(sys.argv[1]));print(d['decision'],'-',d['why'])" "$AG_EVID/AG_FREEZE.json")";;
      75) ev "watchdog: credit ran out during validation (attempt void, kept); back to probing"; nap; continue;;
      3) ev "watchdog: cap reached during validation"; finish "cap reached during validation";;
      *) ERRS=$((ERRS+1)); ev "watchdog: validation failed (exit $rc, error $ERRS/3; log data_v4/ag_r2_validate.log)"
         [ $ERRS -ge 3 ] && { ev "watchdog: giving up after 3 errors - needs the boss"; exit 1; }; nap 60; continue;;
    esac
  fi
  bash "$AG/run_ag_r2.sh"; rc=$?
  case $rc in
    0) finish "run_ag_r2 exit 0";;
    75) ev "watchdog: credit ran out during the formal run; back to probing"; nap;;
    2) ev "watchdog: run_ag_r2 not ready (exit 2)"; nap;;
    *) ERRS=$((ERRS+1)); ev "watchdog: run_ag_r2 exit $rc (error $ERRS/3)"
       [ $ERRS -ge 3 ] && { ev "watchdog: giving up after 3 errors - needs the boss"; exit 1; }; nap 60;;
  esac
done
