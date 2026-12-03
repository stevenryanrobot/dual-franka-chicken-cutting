# Superseded (kept): retry follows the executed line, but the line came from the
# observed centroid shift, and the probe/regrasp still moved the support piece

Same results as superseded_pre_retry_fix for acceptance (13/13 OK, 0.25/0.125
peak gate FAIL) and confusion (TP12 FP0 FN0 TN14). recover: slip_push seed501
ABORTED (SUPPORT_NOT_ESTABLISHED on the retry: support height was stale).
Diagnosis (runs/, seed 501): (1) the probe dragged before the pad reached the
probe force (pad slid), (2) the return stroke at 3 N shoved the support piece
~14 mm past its start toward the cut, (3) the re-grasp moved the pressed pad
sideways, dragging the piece under the old cut line -> retries cut extra
strips. Fixed in the next commit.
