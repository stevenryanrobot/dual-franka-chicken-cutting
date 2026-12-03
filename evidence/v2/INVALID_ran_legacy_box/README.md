# INVALID as fillet evidence — these runs used the legacy box model

Commit ba82616 claimed to switch the Config defaults to tissue_model='fillet',
knife_model='knife6', but the text replacement silently did not apply
(the two fields were not adjacent in config.py). These three suites were
launched with default configs and therefore ran the FIRST-ROUND BOX tissue and
box knife, although the directories were named "*_fillet". They are kept here
for transparency only and must not be cited as chicken-breast results.
Corrected runs (after the default was actually changed) are in evidence/v2/.
