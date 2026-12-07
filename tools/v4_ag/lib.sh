# shared settings for v4_ag/*.sh (sourced). Every path can be overridden by env (the dry run points them at scratch).
# Never `set -x` here or in any caller: the OpenAI key is in the environment of the probe / runner subshells.
CC=$HOME/Documents/chicken_cutting
AG=$CC/v4_ag
MAINREPO=$CC/dual_franka_cutting
PY=$MAINREPO/.venv/bin/python
AG_TAG=${AG_TAG:-v4-prereg-r2}                          # code of the round-2 AG runs = this tag, clean worktree
AG_WT=${AG_WT:-$CC/wt_v4_ag_r2}                         # detached worktree at $AG_TAG
AG_EVID=${AG_EVID:-$MAINREPO/evidence/v4}               # evidence root (formal/, formal_api_error_quota/, AG_FREEZE.*)
AG_DATA=${AG_DATA:-$CC/data_v4}                         # logs + videos
AG_LEDGER=${AG_LEDGER:-$CC/data_v3/gpt_ledger.jsonl}    # global GPT ledger (planner writes; v3 path kept)
AG_STATE=${AG_STATE:-$CC/v3_jobs/state}                 # v4_AG_R2.done goes here
AG_HOOK=${AG_HOOK:-$AG/on_ag_done.sh}
AG_PREFIX=${AG_PREFIX:-formal_r2}                       # round-2 ledger tags: formal_r2/... (v4_w7 runners), formal_r2_validate/...
AG_CAP=${AG_CAP:-3000}                                  # round-2 call cap (validation + formal + retries; probes excluded)
AG_SUITES=${AG_SUITES:-"S3 S2 S1 C"}                    # priority order (BRIEF B / v4_w5 BRIEF 3.2)
AG_WORKERS=${AG_WORKERS:-4}
PROBE_INTERVAL=${PROBE_INTERVAL:-600}
PROBE_LOG=$AG_DATA/credit_probe.log
EVENTS=$AG_DATA/ag_r2_events.log
GENUINE=$AG_DATA/ag_r2_genuine_api_errors.txt          # API_ERROR trials NOT caused by quota (probe OK right after): stay as failures
mkdir -p "$AG_DATA" "$AG_STATE"

ev(){ echo "$(date '+%F %T') $*" | tee -a "$EVENTS"; }

# one probe; logs "time result [context]" to credit_probe.log; echoes the result line. Key only inside the subshell.
probe(){
  local r
  if [ -n "${AG_MOCK_PROBE:-}" ]; then r=$("$PY" "$AG/probe.py" 2>/dev/null)
  else r=$( set -a; . "$HOME/.config/openai.env"; set +a; "$PY" "$AG/probe.py" 2>/dev/null ); fi
  [ -n "$r" ] || r="ERR NoOutput"
  echo "$(date '+%F %T') $r${1:+ ($1)}" >> "$PROBE_LOG"; echo "$r"
}
is_quota(){ case "$1" in "429 insufficient_quota"*|"429 credit_balance_exhausted"*) return 0;; *) return 1;; esac; }

# round-2 GPT calls so far (ledger lines whose tag starts with $AG_PREFIX)
r2_count(){ "$PY" - "$AG_LEDGER" "$AG_PREFIX" <<'EOF'
import json,sys,os
p,pre=sys.argv[1],sys.argv[2];n=0
if os.path.exists(p):
    for l in open(p):
        l=l.strip()
        if l and (json.loads(l).get('tag') or '').startswith(pre):n+=1
print(n)
EOF
}

# clean detached worktree at the tag (created on first use; never modified)
ensure_wt(){
  [ -n "${AG_DRYRUN:-}" ] && return 0
  git -C "$MAINREPO" rev-parse -q --verify "refs/tags/$AG_TAG" >/dev/null || { ev "tag $AG_TAG does not exist yet"; return 1; }
  [ -d "$AG_WT" ] || git -C "$MAINREPO" worktree add --detach "$AG_WT" "$AG_TAG" >/dev/null 2>&1
  [ "$(git -C "$AG_WT" rev-parse HEAD)" = "$(git -C "$MAINREPO" rev-parse "$AG_TAG^{commit}")" ] || git -C "$AG_WT" checkout -q --detach "$AG_TAG"
  [ -z "$(git -C "$AG_WT" status --porcelain --untracked-files=no)" ] || { ev "worktree $AG_WT is dirty"; return 1; }
}
