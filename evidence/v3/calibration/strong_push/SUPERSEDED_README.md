# Superseded strong-push grids (kept, not deleted)

* `grid_superseded_coarse/` — constant force 5 / 7.5 (/10) N x 0.2 / 0.4 s, seeds 40200-40204 (18 of 30 trials ran).
  5 N already flung the meat off the board (node-mean slip 0.75-3.7 m) on 2/5 seeds: once the support pad loses
  contact only board friction (~1-1.5 N for 0.15 kg) resists, so any force pulse well above that launches the meat.
  On the other seeds 5 N gave 16-33 mm. Slip there was measured over 3 s including the method's recover motions.
* `grid_superseded_force_fine/` — constant force 3 / 3.5 / 4 N x 0.2 / 0.4 s, seeds 40200-40209, method stops acting
  at its first fault (pure push response over 1.5 s). Stopped early: already at 3 N / 0.2 s the response was bimodal
  (10 mm; 73 mm; 366 mm off the board).
Conclusion: a constant-force pulse cannot give a controlled 15-25 mm slip with the meat still on the board. The strong
push therefore uses the displacement-bounded "hand" push (`cfg.dist_push_distance`, `Simulation.hand_push`); the weak
push keeps its original constant-force definition.
