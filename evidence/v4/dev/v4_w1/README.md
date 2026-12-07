# v4 A1 — vision_probe false negatives (v4_w1)

## Change (commit 8b39e46, branch v4/v4_w1)
`fl_probe_drag = 0.020`: the fillet vision_probe drags the support half **20 mm** instead of 10 mm
(`verify_probe_distance`, still used by the box model). Nothing else in the probe changed: same press force (3 N),
same tracking, same thresholds (`verify_follow_ratio` 0.03, `fl_verify_min_kerf` 2.5 mm). Not a threshold change.
Other probe-motion parameters were added for the experiment and are OFF by default (`fl_probe_regrip`,
`fl_probe_frames`, `fl_probe_unload`, `fl_probe_hold`=0.3 s as v3).

## Why (offline analysis of v3 results, `scripts/v4_probe_fn_analysis.py`, `v3_probe_rows.json`)
368 vision_probe calls in v3 formal/dev results: TP 232, FN 114, FP 16, TN 6 (label = graph truth at the probe,
logged for offline evaluation only). Most "FP" are I3 tip trims whose truth flag uses the 15 % piece threshold;
real FPs: stiffness_ood 71504 (broken fraction 0.86) and G resist_high 73205 (0.69): partial cuts, kerf open,
free half did not follow (ratio 0.01-0.03).
FN mechanism (probe lab, ground-truth diagnostics): the pad slides on the soft meat. With a 10 mm pad stroke
the support half near the cut moves only ~1-3 mm (mean node displacement), so the surface kerf of a through-cut
stays closed (< 2.5 mm) in at least one of the three segments while the free half does not follow (ratio ~0).

## Method (development seeds only; formal seeds never run)
`scripts/v4_probe_lab.py`: SM sequence up to the first `verify`, full state snapshot (MuJoCo integration state +
tissue + executor + sim bookkeeping), then every probe variant from the **identical** state (restore checked:
repeated v3 variant bit-identical). Negatives: partial cuts made by stopping the stroke early (`--cut-timeout`
3-9 s) or leaving a bottom hinge (`--bottom-clear` 3/5/8 mm).

### Tuning seeds 47000-47199 (variant choice) — `lab/r1/`, `lab/r1_confusion.md`
51 probe states (33 separated, 18 partial cuts; S1 normal + partial cuts + S2 slip/bump/stiffness/...):

| variant | TP | FN | FP | TN | min follow ratio over partial cuts |
|---|---|---|---|---|---|
| v3 (10 mm) | 23 | 10 | 0 | 18 | 0.030 (at the threshold) |
| drag 20 mm | 29 | 4 | 0 | 18 | 0.039 |
| regrip 28 mm + drag 20 mm | 29 | 3 | 0 | 18 (1 error) | 0.079 |
| drag 15 / multi-frame max kerf / unload pad before view | 15/2, 13/4, 13/4 (subset) | | 0 | | no or little effect |

Choice: drag 20 mm (same FN reduction as regrip, no extra pad motion). Remaining FN on tuning seeds:
slip_push_weak 47103/47104 — true node gap 8-10 mm but the visible kerf stays < 2.5 mm (support half moves ~4 mm).

### Held-out seeds 47200-47241 — SM full episodes, paired (`sm_holdout/`)
Same seed, same code, only the probe differs. Before the first verify the runs are identical (0/42 first-probe
states differ in truth), so the first-probe confusion is paired.

| probe | SM success | first probe TP/FN/FP/TN | all probes TP/FN/FP/TN |
|---|---|---|---|
| v3 (10 mm) | 33/42 | 27/8/1/3 | 33/19/1/3 |
| drag 20 mm | **36/42** | 32/3/**0**/4 | 36/6/**0**/6 |

Per class (success v3 -> drag20; full table `sm_holdout/summary.md`): S1 normal 20/20 -> 20/20 (probe FN 7 -> 1,
mean cut strokes 1.40 -> 1.10); slip_push_weak 3/4 -> 4/4 (RELEASED_UNVERIFIED removed); slip_push_strong 4/4 -> 4/4;
bump_after_cut 3/4 -> 3/4; push_occlusion_sync 2/3 -> 3/3; stiffness_ood 1/4 -> 2/4 (v3 FP at 47235: 17 % cut,
kerf open, follow 0.023 -> released uncut; drag 20 mm: follow 0.092 -> NOT separated -> re-cut -> success);
shape_ood 0/3 -> 0/3 (TISSUE_SLIP / RECOVER_RETRACT_PATH_BLOCKED = A4, v4_w6).
### Held-out partial cuts 47380-47396 — probe lab, paired (`lab/holdout_neg/`, `lab/holdout_neg_confusion.md`)
17 states (2 h of the 3 mm bottom-clearance runs actually cut through -> 3 separated, 14 partial):

| variant | TP | FN | FP | TN |
|---|---|---|---|---|
| v3 (10 mm) | 0 | 3 | 1 (47387: 52 % cut, follow 0.027) | 13 |
| drag 20 mm | 2 | 1 | 1 (47389: 5 mm bottom hinge, 99 % cut, follow 0.029; v3 there 0.044) | 13 |

**False positives over all held-out data (SM first+later probes and lab): v3 2, drag 20 mm 1** — not more, but
one NEW case (47389) that v3 got right. The FP guard is still the 0.03 follow ratio; a nearly severed piece hinged
at the bottom barely pulls the free half, at either drag distance. Reported as a remaining limitation.

## Not fixed (honest list)
- bump_after_cut 47229 (both probes): the bump lands during the first probe (free half "follows", ratio -6: a
  correct cautious NO); the retry then re-cuts the old executed line although the meat was shoved -> kerf closed,
  RELEASED_UNVERIFIED. Retry-after-disturbance, not probe motion.
- slip_push_weak tuning 47103/47104: real gap but visible kerf closed (pad slides; more drag does not move it).
- The partial-cut negatives are synthetic (early stop / bottom hinge); v3's two real FPs are partial cuts of that
  kind. held-out: one FP each for v3 (47387) and drag 20 mm (47389).
