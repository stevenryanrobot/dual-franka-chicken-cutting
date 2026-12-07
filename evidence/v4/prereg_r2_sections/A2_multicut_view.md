# PREREGISTRATION r2 — section A2: next-cut observe with a clear view (draft, v4_w2)

## Problem (round 1)
S3 I1 (AG): 4 of 7 completed trials failed with the first cut accurate (1.0–1.5 mm) and the second (2/3) line 12.0–14.3 mm
off. After a verified cut the support pad stays pressed on the piece just cut; the next-cut `observe` therefore sees the
meat with the pad (and the retracted knife) over it, the observed long axis starts at the pad (dev 40300: 134 mm seen vs
~159 mm), and every fraction of that length is shifted. The v3 post-freeze candidate (lift the pad 6 cm and slide it 6 cm)
fixed I1@40300 but still left the pad inside the top camera's view of the thick end, which moved the default (null) line
after an I3 tip trim by 14.2 mm (AG I3@40301); it was not used in round 1.

## Change (skill layer, shared by every planner that uses several cuts)
`SkillExecutor.clear_view()`: in the `observe` that starts the NEXT cut (state VERIFIED, fillet model) both tools first
return to their **start poses** (the poses from which the first `observe` of every episode sees the meat unoccluded):
knife up to its start height, then across to its start pose (own +y side); pad straight up to its start height, then across
to its start pose (−y side). The meat is free meanwhile (as during `recover`); `stabilize` re-places the pad as before.
Motions use the normal `move()` (IK + collision preflight of the whole path; failures are faults as before).
- Not touched: the first observe, re-cut passes after NOT separated (they follow the executed line), the default
  single-cut path (S1/S2/G, SM never observes in VERIFIED) — default-path byte identity unaffected.
- Cost: ~7–8 s of simulated time per extra cut (S3 limit 240 s unchanged).

## Development evidence
See `evidence/v4/dev/v4_w2/A2_A3_before_after.md` (scripted sequences on v4_w2 tuning seeds 48000–48004 and held-out
48200–48204, before = same code with the switch off; round-1 AG I1 decision replays on 48100–48106).
