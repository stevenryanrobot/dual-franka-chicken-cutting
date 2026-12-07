# v4_w6 — A4 hold / recover (dev evidence)
Method change: commit c6af24c (`skills.py` do_cut: lateral seam tracking frozen once the blade reference is
`EMBED_DEPTH` = 4 mm below the observed surface). Mechanism, decisions and all tables: `workers/v4/v4_w6_STATUS.md`.

- `tune/base`, `tune/ER`: tuning seeds 47400–47411 (SM). base = master 756abc8. ER = dev toggle W6_VARIANT=ER
  (WIP commit d28a1f6): the same freeze as c6af24c plus an alternative recover-retract path (R) that was never
  triggered (every recover_log retract_path is the plain straight-up 'confirmed'), so ER behaves as c6af24c.
  ER console.txt contain `W6DIAG` lines: a diagnostic print of the observed shift, the knife lateral reference and the
  simulator-truth node-mean shift (truth printed only, never used by the method).
- `holdout/base`, `holdout/final`: held-out seeds 47600–47609 (SM), final = c6af24c. Reported only, not tuned on.
- Per episode: result.json, config.json, console.txt. timeseries.csv.gz (42 MB) kept outside git in
  `~/Documents/chicken_cutting/data_v4/w6/` (same layout).
- Tables: `scripts/v4_w6_summary.py <root> base,ER` and `scripts/v4_w6_slipdetail.py <root> base,ER <kinds>`
  (the slip-detail script reads simulator truth offline only).
