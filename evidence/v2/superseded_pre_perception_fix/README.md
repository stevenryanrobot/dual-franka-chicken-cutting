# Superseded fillet + legacy evidence (kept, not deleted)

Run on the true fillet + knife6 defaults (after the default fix), but BEFORE:
 - steeper perception camera for fillet scenes (the dome hid ~12 mm of the far
   rim -> ~14 mm centroid bias; cut chord then fell partly outside the blade's
   working section: seeds 500/503/505 left uncut heel-side links),
 - cut point centred on the visible chord,
 - vision_probe for fillet probing along the executed cut line (re-estimating
   the frame from two separated halves gave UNSUPPORTED_SEAM_ORIENTATION, 502/508),
 - knife edge going to 0.5 mm above the board (2 mm left the bottom layer
   squashed but intact, 502),
 - bumpless servo/cut start (5 N inertial wrist spike, no contact).

Results at that point: acceptance PASS (13 runs); confusion TP7 FP1 FN0 TN16,
2 no-judgement (FP = short_cut_6.5s_seed521, follow ratio 0.030 at a 70 % cut);
nominal full-cut success 7/12; recover 8/8 as expected.
The legacy box acceptance here predates the bumpless servo change.
