#!/usr/bin/env bash
# Round-2 AG formal runs (manual entry; credit_watchdog.sh calls it). Resumable: the runners skip trials with result.json
# and delete leftover .tmp dirs. Code = clean worktree at tag v4-prereg-r2 ($AG_WT); output -> main repo evidence/v4/formal.
#   bash run_ag_r2.sh [--suites "S3 S2 S1 C"] [--workers 4]
# Order: suites in the given priority (default S3 -> S2 -> S1 -> ablation C); inside a suite the v4_w7 runners submit in
# seed rotation (every cell gets seed index i before any cell gets i+1).
# Prompt variant: from evidence/v4/AG_FREEZE.json (decision r2|v3; refuses to start without it).
# Round-2 cap: AG_CAP (3000) ledger lines tagged formal_r2* (validation + trials + retries). Enforced per request by the
#   planner (AG_BUDGET_TAG_PREFIX/AG_BUDGET_LIMIT) and here before each suite; remaining trials -> AG_R2_BUDGET_EXHAUSTED.md.
# Quota: on any API_ERROR trial a probe is sent; 429 insufficient_quota/credit_balance_exhausted -> the runner is killed
#   at once (no new trials), quota trials are moved to formal_api_error_quota/ (kept) and this script exits 75.
#   Probe OK -> it was a genuine API error: the trial stays a failure (listed in data_v4/ag_r2_genuine_api_errors.txt).
# Exit: 0 all suites finished (or cap reached, logged) | 75 quota | 2 not ready (no tag / no AG_FREEZE) | 1 runner error.
# Never `set -x`: the key is in the runner's environment (sourced in its subshell only).
set -u
. "$(dirname "$0")/lib.sh"
while [ $# -gt 0 ]; do case $1 in --suites) AG_SUITES=$2; shift 2;; --workers) AG_WORKERS=$2; shift 2;; *) echo "unknown arg $1"; exit 2;; esac; done
RLOG=$AG_DATA/ag_r2_runner.log
FREEZE=$AG_EVID/AG_FREEZE.json
[ -f "$FREEZE" ] || { ev "run_ag_r2: $FREEZE missing (agent-side freeze validation not done) - not starting"; exit 2; }
VARIANT=$("$PY" -c "import json,sys;print(json.load(open(sys.argv[1]))['decision'])" "$FREEZE")
case $VARIANT in r2|v3) ;; *) ev "run_ag_r2: bad decision '$VARIANT' in $FREEZE"; exit 2;; esac
ensure_wt || exit 2

runner_cmd(){   # $1 suite -> argv of the formal runner (or the dry-run stub)
  if [ -n "${AG_RUNNER_CMD:-}" ]; then echo "$AG_RUNNER_CMD $1"; return; fi
  local w=$AG_WORKERS
  if [ "$1" = C ]; then [ "$w" -gt 6 ] && w=6
    echo "$PY $AG_WT/scripts/v3_ablation_run.py --round 2 --groups C --workers $w --out-root $AG_EVID/formal/G"
  else echo "$PY $AG_WT/scripts/v3_formal_skill.py --suite $1 --method AG --round 2 --workers $w --out-root $AG_EVID/formal"; fi
}
list_cmd(){ if [ "$1" = C ]; then echo "$PY $AG_WT/scripts/v3_ablation_run.py --round 2 --groups C --list"
            else echo "$PY $AG_WT/scripts/v3_formal_skill.py --suite $1 --method AG --round 2 --list"; fi; }

budget_report(){   # trials of the not-finished suites without result.json -> BUDGET_EXHAUSTED
  local f=$AG_EVID/formal/AG_R2_BUDGET_EXHAUSTED.md n; mkdir -p "$AG_EVID/formal"
  n=$(r2_count)
  { echo "# AG round 2: call cap reached"; echo; echo "- $(date '+%F %T'): $n ledger requests tagged $AG_PREFIX* >= cap $AG_CAP; no further AG/C trials are started."
    echo "- Trials without result (recorded as BUDGET_EXHAUSTED, not run):"; echo
    for s in "$@"; do
      if [ -n "${AG_DRYRUN:-}" ]; then echo "  - (dry run) suite $s"; continue; fi
      ( cd "$AG_WT"; PYTHONPATH=$AG_WT/src $(list_cmd "$s") 2>/dev/null ) | while read -r a b c d e; do
        if [ "$s" = C ]; then [ "$b" = C ] || continue; p=$AG_EVID/formal/G/C/$c/seed_$d
        else [ "$a" = "$s" ] || continue; p=$AG_EVID/formal/$s/AG/$b/seed_$c; fi
        [ -f "$p/result.json" ] || echo "  - ${p#$AG_EVID/}"
      done
    done; } > "$f"
  ev "run_ag_r2: CAP REACHED ($n >= $AG_CAP); remaining trials listed in $f"
}

ev "run_ag_r2: start suites='$AG_SUITES' workers=$AG_WORKERS variant=$VARIANT tag=$AG_TAG r2_calls=$(r2_count)/$AG_CAP"
set -- $AG_SUITES
while [ $# -gt 0 ]; do
  s=$1
  if [ "$(r2_count)" -ge "$AG_CAP" ]; then budget_report "$@"; exit 0; fi
  ev "run_ag_r2: suite $s: $(runner_cmd "$s" | sed "s|$HOME|~|g")"
  FIFO=$(mktemp -u "$AG_DATA/.ag_r2_fifo.XXXX"); mkfifo "$FIFO"
  ( cd "${AG_WT}" 2>/dev/null || cd "$AG"
    if [ -z "${AG_DRYRUN:-}" ]; then set -a; . "$HOME/.config/openai.env"; set +a; fi
    export OPENAI_MODEL=gpt-6-astra AG_PROMPT_VARIANT=$VARIANT AG_BUDGET_TAG_PREFIX=$AG_PREFIX AG_BUDGET_LIMIT=$AG_CAP \
           DUALCUT_GPT_LEDGER=$AG_LEDGER MUJOCO_GL=egl PYTHONUNBUFFERED=1 PYTHONPATH=$AG_WT/src
    if [ -n "${AG_DRYRUN:-}" ]; then exec setsid $(runner_cmd "$s")
    else exec setsid systemd-run --user --scope -q -p MemoryMax=30G $(runner_cmd "$s"); fi ) > "$FIFO" 2>&1 &
  RPID=$!; quota=0; budget=0
  while IFS= read -r line; do
    echo "$line" >> "$RLOG"
    case $line in *BUDGET_EXHAUSTED*) budget=1;; esac
    case $line in *'"failure_reason": "API_ERROR"'*)
      t=$(echo "$line" | sed -n 's/.*"trial": "\([^"]*\)".*/\1/p'); [ "$s" = C ] && t="G/$t"
      p=$(probe "mid-run after API_ERROR $t")
      if is_quota "$p"; then
        ev "run_ag_r2: QUOTA during $s ($p) after $t: stopping the runner now"
        kill -TERM -- -"$RPID" 2>/dev/null || kill -TERM "$RPID" 2>/dev/null; quota=1; break
      else echo "$t probe=$p $(date '+%F %T')" >> "$GENUINE"; ev "run_ag_r2: API_ERROR $t but probe '$p' -> genuine API error, trial stays a failure"; fi;;
    esac
  done < "$FIFO"
  if [ $quota = 1 ]; then
    sleep 5; kill -KILL -- -"$RPID" 2>/dev/null; wait "$RPID" 2>/dev/null; rm -f "$FIFO"
    "$PY" "$AG/move_api_error_quota_r2.py" --do >> "$RLOG" 2>&1
    ev "run_ag_r2: quota trials moved to formal_api_error_quota/ (see $RLOG); back to probing"; exit 75
  fi
  wait "$RPID"; rc=$?; rm -f "$FIFO"
  ev "run_ag_r2: suite $s runner exit $rc (r2_calls=$(r2_count)/$AG_CAP)"
  if [ $budget = 1 ] || [ "$(r2_count)" -ge "$AG_CAP" ]; then budget_report "$@"; exit 0; fi
  [ $rc = 0 ] || { ev "run_ag_r2: suite $s did not finish (exit $rc)"; exit 1; }
  shift
done
ev "run_ag_r2: all suites finished ($AG_SUITES); r2_calls=$(r2_count)/$AG_CAP"
exit 0
