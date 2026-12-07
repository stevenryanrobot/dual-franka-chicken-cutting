| variant | kind | N | success | RELEASED_UNVERIFIED | other fails | mean cuts | probe FN | probe FP | per-seed |
|---|---|---|---|---|---|---|---|---|---|
| drag20 | bump_after_cut | 4 | 3 | 1 | Counter() | 1.75 | 3 | 0 | 47228:S 47229:RELEASED 47230:S 47231:S |
| v3probe | bump_after_cut | 4 | 3 | 1 | Counter() | 1.75 | 3 | 0 | 47228:S 47229:RELEASED 47230:S 47231:S |
| drag20 | normal | 20 | 20 | 0 | Counter() | 1.10 | 1 | 0 | 47200:S 47201:S 47202:S 47203:S 47204:S 47205:S 47206:S 47207:S 47208:S 47209:S 47210:S 47211:S 47212:S 47213:S 47214:S 47215:S 47216:S 47217:S 47218:S 47219:S |
| v3probe | normal | 20 | 20 | 0 | Counter() | 1.40 | 7 | 0 | 47200:S 47201:S 47202:S 47203:S 47204:S 47205:S 47206:S 47207:S 47208:S 47209:S 47210:S 47211:S 47212:S 47213:S 47214:S 47215:S 47216:S 47217:S 47218:S 47219:S |
| drag20 | push_occlusion_sync | 3 | 3 | 0 | Counter() | 2.67 | 1 | 0 | 47239:S 47240:S 47241:S |
| v3probe | push_occlusion_sync | 3 | 2 | 0 | Counter({'EPISODE_TIMEOUT': 1}) | 2.67 | 2 | 0 | 47239:S 47240:EPISODE_ 47241:S |
| drag20 | shape_ood | 3 | 0 | 0 | Counter({'RECOVER_RETRACT_PATH_BLOCKED': 2, 'TISSUE_SLIP': 1}) | 2.00 | 0 | 0 | 47236:RECOVER_ 47237:TISSUE_S 47238:RECOVER_ |
| v3probe | shape_ood | 3 | 0 | 0 | Counter({'RECOVER_RETRACT_PATH_BLOCKED': 2, 'TISSUE_SLIP': 1}) | 2.00 | 0 | 0 | 47236:RECOVER_ 47237:TISSUE_S 47238:RECOVER_ |
| drag20 | slip_push_strong | 4 | 4 | 0 | Counter() | 2.50 | 0 | 0 | 47224:S 47225:S 47226:S 47227:S |
| v3probe | slip_push_strong | 4 | 4 | 0 | Counter() | 2.50 | 0 | 0 | 47224:S 47225:S 47226:S 47227:S |
| drag20 | slip_push_weak | 4 | 4 | 0 | Counter() | 1.00 | 0 | 0 | 47220:S 47221:S 47222:S 47223:S |
| v3probe | slip_push_weak | 4 | 3 | 1 | Counter() | 2.00 | 5 | 0 | 47220:S 47221:RELEASED 47222:S 47223:S |
| drag20 | stiffness_ood | 4 | 2 | 1 | Counter({'EPISODE_TIMEOUT': 1}) | 3.00 | 1 | 0 | 47232:S 47233:EPISODE_ 47234:RELEASED 47235:S |
| v3probe | stiffness_ood | 4 | 1 | 0 | Counter({'EPISODE_TIMEOUT': 1, 'RECOVER_RETRACT_PATH_BLOCKED': 1, 'EVAL_FAILED_AFTER_METHOD_COMPLETE': 1}) | 2.25 | 2 | 1 | 47232:S 47233:EPISODE_ 47234:RECOVER_ 47235:EVAL_FAI |
