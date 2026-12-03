# Superseded (kept): final model, but before "retry follows the executed cut line"

Same code as the final runs except do_observe after an unverified cut
re-estimated the cut line from the (separated) meat; in Isaac this produced a
new parallel line ~14 mm away and cut off an 11 % strip (cut_w3 problem 5).
Results here: acceptance 13/13 scenarios OK, gates 0.5/0.25 ms PASS,
0.25/0.125 ms peak 21.6 % FAIL (passed=false); confusion TP12 FP0 FN0 TN14;
recover 8/8 as expected (slip_push seed501: conservative FN -> re-cut on a
re-estimated line -> COMPLETE).
