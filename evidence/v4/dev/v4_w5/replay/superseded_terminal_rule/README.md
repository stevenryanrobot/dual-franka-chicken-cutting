Superseded replay results (kept, not used).
v3skills/S3/I1_three_pieces/src_72106__dev_48403 (run 00:37): after the 2 extra passes were used up (3x verify NOT
separated) the replay applied the source trace's final action 'release' -> RELEASED_UNVERIFIED. The source trace never
reached exhaustion (it released after a verified cut), so that action was not a decision GPT made in this situation.
Replay rule changed in c2b5911: on exhaustion -> abort unless the trace itself ended there (every round-1 GPT trace that
reached exhaustion aborted). Rerun with the same seed under the new rule in ../v3skills/. Only the failure label differs
(both are failures).
