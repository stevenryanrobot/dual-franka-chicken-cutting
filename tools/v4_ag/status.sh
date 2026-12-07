#!/usr/bin/env bash
# Progress of AG round 2: last probes, freeze decision, round-2 calls used / cap, N per cell (results present), events.
set -u
. "$(dirname "$0")/lib.sh"
echo "== probes (last 5, $PROBE_LOG)"; tail -5 "$PROBE_LOG" 2>/dev/null || echo "(none yet)"
echo "== freeze"; if [ -f "$AG_EVID/AG_FREEZE.json" ]; then "$PY" -c "import json,sys;d=json.load(open(sys.argv[1]));print(d['time'],'decision',d['decision'],'-',d['why'])" "$AG_EVID/AG_FREEZE.json"; else echo "not yet (evidence/v4/AG_FREEZE.json missing)"; fi
echo "== round-2 GPT calls: $(r2_count) / $AG_CAP  (ledger tags $AG_PREFIX*; probes not counted)"
echo "== N per cell (result.json present; failure reasons)"
"$PY" - "$AG_EVID/formal" <<'EOF'
import json,sys,collections
from pathlib import Path
F=Path(sys.argv[1]);cells=collections.defaultdict(list)
for f in sorted(list(F.glob('S[123]/AG/*/seed_*/result.json'))+list(F.glob('G/C/*/seed_*/result.json'))):
    r=json.loads(f.read_text());cells[str(f.parent.parent.relative_to(F))].append(r.get('failure_reason') or 'OK')
if not cells:print('(no round-2 AG results yet)')
for k,v in cells.items():
    c=collections.Counter(v);print(f"{k:45s} N={len(v):3d} success={c.get('OK',0):3d}  "+' '.join(f'{a}:{b}' for a,b in c.items() if a!='OK'))
EOF
echo "== quota-moved trials: $(find "$AG_EVID/formal_api_error_quota" -name result.json 2>/dev/null | wc -l)"
echo "== done flag: $( [ -f "$AG_STATE/v4_AG_R2.done" ] && cat "$AG_STATE/v4_AG_R2.done" || echo no)"
echo "== events (last 8)"; tail -8 "$EVENTS" 2>/dev/null
