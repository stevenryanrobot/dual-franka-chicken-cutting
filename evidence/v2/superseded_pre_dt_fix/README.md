# Killed partial runs (kept): kerf cue in place, but still dt = 1 ms

Stopped when cut_w3 (Isaac port) showed that at dt = 1 ms a knife held still
in the process zone does ~1.9 mJ of fracture work (explicit-integration
chatter of light nodes against the process-zone stiffness). Fix: stability
cap on the per-link process stiffness + fillet default dt 0.5 ms (see STATUS_v2).
