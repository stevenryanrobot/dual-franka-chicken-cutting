# PREREGISTRATION — cut_w1 sections (S2 classes, strong push calibration, S3 instructions, AG parameters, runner)

Draft by cut_w1 for the 管家 to merge. Code references are to the commit that carries this file.
Everything below was fixed **before any method was run on a disturbed/S3 scene of the formal seed ranges**; the only
method runs used for design were development-seed checks that the scenes do what they say (listed in §2.3 / §3.6).

---------------------------------------------------------------------------------------------------------------
## 1. S2 — 8 classes × 5 trials per method (`dualcut.v3.scenarios.s2_overrides(kind, seed)`)

Base scene of every S2 trial = the in-distribution scene of the same seed (`train_overrides(seed)`: mesh ∈
{fillet_v1, s1, s2}, scale x/y/z ∈ U[0.95,1.15], position ±10 mm, yaw ±0.15 rad, friction U[0.6,1.0], fl_k U[20,30],
knife_contact_always=1) plus the class's perturbation. All random draws are deterministic in the seed
(`np.random.default_rng([seed, 2])`, draws in the order written). **Every disturbance is triggered by simulation
time**, never by a method's state, so it applies identically to SM, AG, DP-state and DP-image. The weak push is a
constant force of `dist_push_force` N in world +y, split equally over all meat nodes, for `dist_push_duration` s. The
strong push is a displacement-bounded "hand" push (`dist_push_distance` > 0, `Simulation.hand_push`): a PD controller
on the meat's node mean follows a minimum-jerk profile of `dist_push_distance` in +y over `dist_push_duration`, total
force capped at `dist_push_force`, distributed in proportion to node mass, nothing afterwards (§2 explains why a
constant force could not be used). The lens
occlusion makes an opaque occluder appear in front of the perception camera (`top`) for the window.
Seeds: class k (order of the table, k = 0..7) uses 71000+100k … 71000+100k+4.

| k | class | perturbation (exact) | trigger | why it is in S2 |
|---|---|---|---|---|
| 0 | `slip_push_weak` | push 2.5 N for 0.2 s (identical to the preview `slip_push`) | t0 ~ U[13,17] s (first cut in progress for every seed: cut starts 10.4–10.6 s, shortest nominal cut 11.2 s) | preview showed it stays under the 12 mm slip gate but presses the kerf shut → verify false negatives → repeated re-cuts (user asked to keep and report it) |
| 1 | `slip_push_strong` | hand push 30 mm / 0.3 s, cap 8 N (calibrated, §2: peak slip median 19 mm, 13.6–27.7 mm) | t0 ~ U[13,17] s (same draw as k=0) | slip clearly above the 12 mm TISSUE_SLIP gate → exercises `recover` (user decision 2) |
| 2 | `lens_occlusion` | occluder for U[2.5,6] s | t0 ~ U[13,16] s | perception loss during the cut |
| 3 | `lateral_offset` | meat centre y = ±U[25,35] mm (sign random; training only ±10 mm) | from the start | out-of-distribution placement |
| 4 | `shape_ood` | unseen mesh `fillet_s3`, uniform scale U[1.2,1.3] (training ≤1.15) | from the start | out-of-distribution shape/size |
| 5 | `stiffness_ood` | fl_k U[10,12.5] (training 20–30) | from the start | out-of-distribution material |
| 6 | `push_occlusion_sync` (C1) | strong push (as k=1) **and** occluder for U[8,10] s, both starting at t0 | t0 ~ U[13,17] s | combination 1, below |
| 7 | `bump_after_cut` (C2) | strong push (as k=1) | t0 ~ U[26,32] s | combination 2, below |

(The preview-era names `slip_push` and `slip_plus_occlusion` keep their old definitions for compatibility; they are not
formal S2 classes.)

### 1.1 Combination classes — motivation, and what the fixed state machine does not cover
The SM's fixed transitions (`RulePlanner`): PAUSED → `recover` if offered else `abort`; verify NOT separated →
`observe` + re-cut **along the executed line** (at most 2 extra passes) → `release`; otherwise the linear sequence
observe→stabilize→align→cut→retract→verify→release. The planners (SM, AG) choose among the same allowed skills; DP
has no skills. The combination classes were chosen from situations where those rules prescribe one fixed reaction
although a different legal reaction exists; they are **not** built to make SM or DP fail: each uses the same physics,
the same calibrated push, durations that the shared `recover` skill can survive (see C1), and the outcome for every
method was unknown when they were fixed.

**C1 `push_occlusion_sync` — "someone reaches across the board".** The person's arm blocks the camera and knocks the
meat at the same moment, during the first cut; the camera stays blocked for 8–10 s. Realistic: in a shared kitchen
line the most common cause of a sudden occlusion is a hand/arm in the camera's view, often touching the product.
- What happens in the skill library (same for SM/AG): the cut loop's next 10 Hz camera check fails → OBSERVATION_UNCERTAIN
  (the slip itself is not observed: the camera is blind) → PAUSED, `recover` offered. `recover` withdraws the knife and
  clears the pad (~7 s of motion) and then re-observes with up to 6 × 1 s of patience, so an 8–10 s occlusion ends
  within its patience (chosen so that the shared skill can survive it, not so that it fails).
- Not covered by the fixed rules: the meat now carries a partial kerf from the interrupted first stroke **and** has
  been displaced ~14–28 mm (§2) while unobserved. SM's rule always continues with `align` on the freshly estimated default
  line; it has no notion of "a partial kerf already exists — continue it / check where it is" (the re-observed line
  may or may not coincide with the existing kerf). A planner reading the perception summary (visible gaps, geometry)
  and the skill results can choose differently (e.g. re-observe once more, or align with `cut_position` to the
  existing kerf, or accept the default line). Whether this helps is the question; it may equally hurt.

**C2 `bump_after_cut` — "the board is knocked late in the task (after the stroke / during the check)".** Same
calibrated push, but late: t0 ~ U[26,32] s. In the nominal SM timeline of 41 development demos (seeds 20000+,
cut_w2's recordings, no disturbance) the first stroke ends at 21.6–40.6 s (median 25.3 s) and the first verification
ends 27.8–58 s; for t0 ~ U[26,32] the push lands after the stroke and before the end of the first verification in
~62 % of scenes, during the stroke in ~14 % (then it acts like `slip_push_strong`), and after the first verification
in the rest (often after the task already ended). The phase actually hit is reported per trial (from the timeline).
- Realistic: an inspection/drag probe is a slow phase in which a person or a neighbouring machine bumps the board.
- Not covered by the fixed rules: if the halves are already separated, a bump during/just before the drag probe moves
  the free half, the probe can report NOT separated, and SM's only reaction is to re-cut **along the executed line**
  — which, after the meat moved, is no longer where the kerf is (risk of cutting a parallel strip, or cutting air).
  Legal alternatives exist that the fixed table never takes: `verify` again (RETRACTED allows it), or `observe` and
  re-align on the visible gap with `cut_position`. Conversely a planner may wrongly accept a disturbed probe; both are
  reported.

Smoke checks (development seeds only, SM, 1–2 per class): see §1.2 — they only confirm that the disturbance happens
and nothing crashes; the design was not changed after them.

### 1.2 Development smoke checks of the S2 classes
`evidence/v3/calibration/s2_smoke/` (SM, seeds 40600–40607 one per class, plus 40616/40617 for C1/C2; definitions
fixed before the runs and unchanged after). Every disturbance fired at its drawn time and every episode ran to the end.

| class | seed | SM success | faults → recoveries | note |
|---|---|---|---|---|
| slip_push_weak | 40600 | yes | TISSUE_SLIP ×2 → 2 | |
| slip_push_strong | 40601 | yes | LATERAL_DEVIATION → 1 | |
| lens_occlusion | 40602 | yes | OBSERVATION_UNCERTAIN → 1 | |
| lateral_offset | 40603 | yes | – | |
| shape_ood | 40604 | yes | TISSUE_SLIP ×2 → 2 | |
| stiffness_ood | 40605 | no (RELEASED_UNVERIFIED) | – | kerf never ≥ 2.5 mm in 3 passes, 1 extra strip |
| C1 push_occlusion_sync | 40606, 40616 | yes, yes | OBSERVATION_UNCERTAIN → 1 each | recover re-observed until the occlusion ended, then re-aligned on the moved meat |
| C2 bump_after_cut | 40607, 40617 | no, no (RELEASED_UNVERIFIED) | – | push at 29.3 / 27.0 s, during the first verify: the pushed free half "followed" the drag 53–56 mm → "not separated" → re-cuts along the executed line, later probes kerf 0.3 mm |

These are single development runs, not estimates of anything.

---------------------------------------------------------------------------------------------------------------
## 2. Strong push calibration (`scripts/v3_calib_strong_push.py`, `evidence/v3/calibration/strong_push/`)
Development seeds only; the 12 mm TISSUE_SLIP gate unchanged. Slip = simulator-truth displacement of the meat's node
mean in +y within 1.5 s of t0 (a scene property, never a method input). Full note: `strong_push/README.md`.
- Constant-force pulses (3–10 N, 0.2–0.4 s; `grid_superseded_*`) are bimodal: with the pad in contact the meat slips
  10–33 mm, when the pad loses contact only board friction (~1–1.5 N) resists and the meat is flung 0.07–3.7 m off
  the board (already at 3 N / 0.2 s on 2/3 seeds). No constant force gives a controlled 15–25 mm slip on the board.
- Hand-push grid (seeds 40200–40209, 0.3 s, cap 8 N): commanded 20 / 25 / 30 mm → peak slip median 12.1 / 15.8 /
  19.7 mm, in 15–25 mm 2 / 6 / 8 of 10, all on the board and observable. **Chosen: 30 mm / 0.3 s / 8 N.**
- Confirmation with full SM episodes, seeds 40200–40219: peak slip min 13.6, median 19.3, max 27.7 mm; > 12 mm 20/20;
  in 15–25 mm 12/20 (slip is larger for an earlier push, i.e. a shallower knife). A fault was raised within 0.3 s of
  the push on 18/20 (TISSUE_SLIP 6, LATERAL_DEVIATION 12 — the knife sits in the kerf and the meat moves under it); on
  the two latest pushes (t0 16.4/16.5 s, 14.9/13.7 mm) no fault fired and the cut continued. SM ran `recover` on
  19/20 and succeeded on 16/20 (reported only to show the scene works; not used to choose parameters).
- `slip_push_weak` keeps the preview `slip_push` (2.5 N / 0.2 s) unchanged.

---------------------------------------------------------------------------------------------------------------
## 3. S3 — new instructions (natural language only; same code for every method)

### 3.1 Parameterised interface (available to every method; `dualcut.skills`)
- `align(cut_position)`: `cut_position = null` → the default line (across the long axis through the middle of the
  visible meat, unchanged v2 behaviour, bit-identical: §3.5). `cut_position = f ∈ [0,1]` → a line across the
  **observed** long axis at fraction f of the visible meat length (open gaps of earlier cuts ≥ 3 mm are not counted, so
  fractions keep referring to the whole piece after a cut has been opened and dragged by verify), measured from the left end (world −y, left-arm side,
  the thick end in every training mesh), using the RGB-D points of the last `observe` (robust extreme points along the
  long axis; chord-centred across the meat like the default). Development check against truth on seeds 40100–40105:
  observed length within 2 mm of the rest length, line position error 0.1–1.1 mm for f ∈ {1/3, 2/3, 0.8}.
- The support pad is re-placed next to the requested line automatically (on the left-arm side whenever ≥ 45 mm of the
  crossed piece is left of the line — true for all S3 lines; placing it on the right makes the left arm reach across
  the cut line and the knife path collides with it, found on development seed 40300). Its distance from the line is
  clip(left piece length / 2, 30 mm, 40 mm) (40 mm = the default; on a ~53 mm piece 40 mm hung over the end, the pad
  slid instead of dragging and the cut error was 7–9.5 mm). Before the pad moves, the knife is lifted and parked on
  its own (+y) side so the arms do not cross (development seed 40300, second line of I1).
- On a parameterised line the cut loop's slip / lateral-deviation check (same 12 mm gate) tracks only the visible
  meat of the piece the line crosses (pieces already separated by earlier cuts move freely), and leaves out a small
  piece being cut off (< 25 % of the crossed volume, with the ±8 mm kerf band). The default line keeps the v2
  whole-meat tracking.
- Several cuts: after a cut is verified separated (state VERIFIED), `observe` starts the next cut (new line); that cut
  must be verified again before `release` counts as complete. After a NOT-separated verify, `observe` starts a re-cut
  pass on the executed line (as before); `align` with null or a position within 0.05 of the executed one follows the
  executed line exactly.
- `verify` / `vision_probe`: unchanged rule (drag + kerf thresholds), mirrored automatically if the pad is on the
  right; the free side is everything beyond 8 mm of the line on the non-pad side. For the small tip piece of I3 the
  probe may be unreliable; this is recorded, not tuned. Success is decided by the oracle evaluator only.
- Planner observation gains camera-derived geometry (`meat_geometry`: long-axis end points, length, top-surface
  thickness near each end, visible gaps along the axis as fractions) and `cut_plan` (cut number, cuts verified,
  current cut_position, pad side). These are perception quantities, not simulator truth.
- GPT tool: `execute_skill{skill: enum, cut_position: number|null, reason: string}`, strict schema; `cut_position`
  non-null for any skill other than align, or outside [0,1], is an illegal choice (rejected, counted, returned to the
  model to choose again).
- SM (`RulePlanner`) is unchanged: it never reads the instruction and always uses the default line, so it cuts the
  meat in half; the evaluator judges it against the instruction. DP is not retrained (cut_w2).

### 3.2 Instructions (goal text given verbatim; targets in `dualcut.v3.evaluator.TASKS`)
| id | instruction (verbatim) | target cut lines (fraction of the rest long-axis extent from the left/−y end) | pieces | valid piece | why |
|---|---|---|---|---|---|
| I1_three_pieces | 把鸡胸切成三段（两刀） | 1/3 and 2/3 | 3 | ≥ 15 % mass | needs two cuts and a non-default line; SM's rules have exactly one line (through the middle) and stop after one verified cut |
| I2_cut_at_third | 在离左端 1/3 处切一刀 | 1/3 | 2 | ≥ 15 % | one cut, but at a position given only in language; SM always cuts the middle (error ≈ L/6 ≫ 8 mm) |
| I3_trim_tip_then_halve | 先把薄的那头修掉（切掉尖端约 1/5），再从中间切开 | 0.8, then the plan centroid (local y = 0) | 3 | ≥ 3 % (tip) | requires deciding which end is thin from perception (thickness at both ends is in `meat_geometry`), an ordered two-cut plan, and a small-piece trim; SM covers none of it |

Success = valid pieces == target, no extra strips (components in [1 %, valid-piece threshold)), every cut within 8 mm of
its target (nearest-target clustering), and the method ended with its own verified release (no watchdog/API/budget/
timeout failure). "Left" is defined for the planner in the tool instructions (world −y end); the instructions never
mention coordinates.

Capability table for SM/DP: they run unchanged; a failure is recorded as 0 with the note "需改规则 / 需重录演示".

### 3.3 Episode limits
S3, every method: `max_agent_steps = 48`, `max_episode_time = 240 s` (S1/S2: 24 / 120 s). Reason: two cuts with up to
two re-cut passes each + a recovery need up to ~2 × 13 skills and ~2 × 90 s of simulated time
(development: one nominal cut ≈ 30 s sim, a slip-recover cut ≈ 80 s).

### 3.4 Seeds
Instruction j (I1, I2, I3 → j = 1, 2, 3) uses seeds 72000+100j … +9: AG all 10, SM/DP-state/DP-image the first 3.

### 3.5 Default path unchanged
`scripts/v3_calib_default_check.py --video`: SM on the preview scene train_overrides(40100) with the extended skill
library reproduces `evidence/v3/preview/SM_P1_normal/timeseries.csv` byte for byte (sha256 6174aac5…). Note: video on
vs off gives two different (each deterministic) trajectories, because the meat renderer rebuilds its cut mesh
path-dependently and the extra overview renders change later perception images; formal runs always record video.

### 3.6 Development runs of the interface (dev seed 40300; superseded runs kept in `evidence/v3/dev/superseded_*`)
Each change below was made because of a development run; before/after are in the superseded folders' READMEs.
| change | development evidence |
|---|---|
| pad on the left-arm side unless < 45 mm of the crossed piece is left of the line | align(1/3) with the pad on the right: PLAN_FAILED (left arm vs knife) |
| pad distance clip(len/2, 30, 40 mm) | 40 mm and 38 mm on a ~53 mm piece: verify false negative (kerf 0.3 mm), cut error 7–9.5 mm; 30 mm: verified, 1.3 mm |
| knife parked on its own side before the pad moves | I1 second line: PLAN_FAILED (knife crossed the left arm's wrist) |
| cut_position along the meat length, gaps excluded | I1 second line (2/3 of the extent incl. 5 mm kerf + 10 mm verify drag): 11.7 mm off target, 7.8 % strip |
| tracking only on the crossed piece | AG I3 second cut (seed 40301): TISSUE_SLIP after the separated tip moved |
| AG instructions: null is the middle line | gpt-6-astra chose align(0.5) for "halves" (S2 dev seeds 40606/40607) |
| tracking ignores a small (< 25 %) cut-off piece; surface height kept if the line band is hidden | I3 tip cut: TISSUE_SLIP twice with whole-meat tracking (AG recovered once, then aborted); tracking only the pad side: hidden by the pad; tracking only the larger side: 1/3 cuts accurate but kerf 0.8 mm → verify false negative |
AG (`gpt-6.2-sol`, before the model change) on I2: `observe, stabilize, align(0.333), cut, retract, verify, release`,
success, cut error 1.3 mm, 7 calls, 0 illegal choices. AG on I3 chose align(0.800) for the thin right end from
`meat_geometry` thickness (before the tracking change: slip, recover, slip, abort). SM on I1/I2/I3: cuts the middle
(I2 error 15 mm; I1/I3 2 of 3 pieces) as expected. Development with `gpt-6-astra` continues until the method freeze
(`W1_METHOD_FROZEN`), results in cut_w1 STATUS.

---------------------------------------------------------------------------------------------------------------
## 4. AG formal parameters
- Model **`gpt-6-astra`** (user, 12-05 late addition 2; the runner refuses any other `OPENAI_MODEL` for formal AG
  trials; preview / early development runs with `gpt-6.2-sol` are not mixed in), OpenAI Responses API; no temperature / reasoning parameters are sent (API
  defaults); `tool_choice` forced to `execute_skill`, `parallel_tool_calls=false`, one conversation per episode
  chained by `previous_response_id`. Instructions text and tool schema are stored (with sha256) in every
  `gpt_trace.json`.
- Retries: client retries off; our own 3 attempts per request with 1 s / 2 s back-off on connection, timeout, 429 and
  5xx errors; still failing → trial failed, `API_ERROR`, counted separately; never re-run to pick results.
- Illegal choices: rejected, not executed, returned to the model; > 3 in an episode → `ILLEGAL_CHOICES` (failure).
- Budget: global ledger `data_v3/gpt_ledger.jsonl` (every attempt, incl. retries/dev/smoke/model comparison); ≥ 3000
  → BUDGET_WARN in STATUS; ≥ 4000 → requests refused (`BUDGET_EXHAUSTED`), the runner stops launching AG trials.
  Expected use: S3 30 trials × ~15–30 calls + S2 40 × ~8–20 + S1 30 × 7 ≈ 1.2–2.0 k.
- Price for the cost estimate: official pages developers.openai.com/api/docs/pricing and /models/gpt-6-astra
  (gpt-6-astra standard tier: input $10.00/M, cached input $1.00/M, output $50.00/M; read 2026-12-05; cache writes
  $12.50/M are not reported separately in usage and not included). Token counts are always reported.
- Task time = simulated time + GPT waiting time (simulation paused at skill boundaries); GPT latency share reported.
- gpt-5.5 small comparison (not in the main tables): S3 I1 and S2 `push_occlusion_sync`, 3 trials each on the first
  3 formal seeds of that cell, `evidence/v3/formal_extra/gpt55/`.

## 5. Runner (`scripts/v3_formal_skill.py`) — skip / resume rules
- `--suite S1|S2|S3 --method SM|AG --round k [--kinds …] --workers N` (≤ 12 simulation processes for cut_w1 in total);
  trial list from `dualcut.v3.scenarios.formal_trials(suite, method, k)` = the §1b seed formulas of round k
  (round 1: S1 70000–70029, S2 class c 71000+100c … +4, S3 instruction j 72000+100j … +9; SM/DP: first 3).
- Rotation: within a job, trials are ordered by seed index first, then class / instruction, so every cell gets its
  first seeds before any cell gets later ones (an early stop leaves balanced N).
- Refuses to run unless PREREGISTRATION.md is committed and the tracked tree is clean; each result records
  `git_commit` (no `+dirty`).
- Idempotent: a trial with `result.json` is skipped. A trial is written to `<trial>.tmp/` and renamed when complete;
  a leftover `.tmp` (interrupted by a crash/reboot, no result) is deleted and the trial is run from the start — this
  is not result picking, an interrupted trial has no result.
- Per trial: `posthoc.capture_pre` before the method acts, oracle evaluation saved, then `posthoc.probe_after`
  (S1/S2; S3 → SKIPPED by the API). Stored: result.json, timeseries.csv.gz, frames.json, gpt_trace.json (AG),
  config.json, console.txt; overview.mp4 in `data_v3/formal_videos/<same path>/` with its sha256 in result.json.
- Launch through `v3_jobs/launch.sh`, one job per suite × method (`w1_<suite>_<method>`); after a reboot
  `v3_resume.sh` restarts unfinished jobs, which continue from the first trial without result.
- Order: S3 (AG, SM) and S2 (AG, SM) first, S1 after.
