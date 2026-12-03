# Superseded: before the vision_probe kerf cue (kept, not deleted)

After the perception/occlusion fixes, but with vision_probe deciding on the
free-half follow ratio only:
 - confusion (evaluation seeds 500-543): TP12 FP2 FN0 TN12 - FPs:
   short_cut_6.5s_seed521 (69 % cut, follow 0.026) and tough_gc90_seed532
   (21 % cut, follow 0.006: the pad slid over the meat, the anchored support
   half barely moved, so "no follow" proved nothing).
 - recover: 8/8 as expected (slip_push_3.5N_lost aborted via TISSUE_UNSTABLE
   watchdog - the fillet was pushed off the board edge - rather than via
   OBSERVATION_UNCERTAIN; still a safe abort).
 - acceptance_fillet: stopped before completion (verify logic changed).
