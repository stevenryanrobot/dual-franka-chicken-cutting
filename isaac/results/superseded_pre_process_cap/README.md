Superseded Isaac v2 stage c/d results and MuJoCo references, run before commit
8c10813 (process-zone stiffness cap; fillet default dt 0.5 ms). Some of them
also straddled uncommitted edits of fillet_tissue.py/skills.py by the boss
(see the sha256_* entries in each JSON). Kept for the record: the stage-c
1 ms "knife held still in the process zone" fracture work (Isaac 1.86 mJ,
MuJoCo 1.91 mJ, both 0 at 0.5/0.25 ms) is the finding that led to 8c10813.
(raw CSV/npz time series of these superseded runs were not kept; JSON + logs only.)
