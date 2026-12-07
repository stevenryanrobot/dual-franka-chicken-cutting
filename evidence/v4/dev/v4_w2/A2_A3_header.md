# v4_w2 — A2 (multi-cut occlusion) + A3 (I3 definition): development before/after

All runs on v4_w2 development seeds only (tuning 48000–48199, held-out 48200–48399). No parameter was tuned: the A2
change has no numeric parameter, and the A3 fractions were chosen from the mass distribution of scene construction on
48000–48399 before any episode ran. No GPT. No formal seed was touched.

**Scripted sequences** (`scripts/v4/w2_dev_episode.py`, a library mechanics check, NOT a method): the instruction's
lines in order — observe, stabilize, align(f), cut, retract, verify per line, then release — with the decisions the
round-1 AG made: after a recoverable fault `recover` then the same align/cut; after NOT separated up to two re-cut
passes on the same line (dev script v2; v1 released at once, its affected episodes are in `superseded_script_v1/`).
- **before** = the v3 behaviour: same code with `SkillExecutor.CLEAR_VIEW=False`; I3 with the v3 definition
  (lines 0.8 then the default/null line, judged by the v3 criterion).
- **after** = v4_w2 code (clear_view v2); I3 with the v4 definition (0.75, then align(0.375); v4 criterion).
  Episodes run with clear_view v1 that had a recover or a NOT-separated verify (the only paths where v2 differs) are in
  `superseded_clear_view_v1/` and were rerun.
- **after_w6E** = v4_w2 code + v4_w6 A4 (c6af24c: lateral tracking frozen once the blade is embedded), i.e. what
  integration will contain; I3 only.
- I2 has a single cut, so the A2 change cannot act before release; I2 "after" doubles as the regression check.
- "cut geometry OK" = the oracle part of success (valid pieces, no strips, every cut within 8 mm) regardless of the
  method's own verify. The gap to "success" is mostly vision_probe false negatives (A1, v4_w1).
