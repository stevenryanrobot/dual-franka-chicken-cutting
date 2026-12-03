Isaac rgbd 0.5 ms runs (and the MuJoCo rgbd 0.5 ms reference) from b1e3032,
before the boss's retry/probe fixes a3bf086 + d097b03: after the first
vision_probe false negative the planner re-cut along a freshly estimated line
~1.4 cm away and cut off an 11 % strip (cut_w3 STATUS problem 5).
Re-run on d097b03 -> ../v2_d_rgbd_dt0.0005_seed0.*
