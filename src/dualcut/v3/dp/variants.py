"""DP variants of the full phase (evidence/v3/dp/VARIANTS.md has the
reasons and results; evidence/v3/dp/SELECTION_RULE.md the selection rule).

Only standard Diffusion-Policy knobs (observation history, prediction /
action horizon, augmentation, schedule, capacity, prev-action in the
observation). Nothing privileged, no hand-written execution rules.
"""
from .dataset import PREV_CMD_SLICE
from .common import OBS_DIM

BASE={'obs_h':2,'img_h':2,'pred_h':16,'act_h':8,'low_index':None,'low_noise':0.,'color_jitter':False,
      'down_dims':[256,512,1024],'lr':1e-4,'warmup':500,'eval_every':1000,'snap_every':10000,
      'patience':10,'min_iters':20000,'improve_rel':.005}
MODEL={'state':{'batch':256,'iters':150000},'image':{'batch':64,'iters':150000}}

VARIANTS={
 # V0: the preview configuration retrained on ~200 demos (baseline)
 'V0':{},
 # V1: longer low-dim observation history (0.8 s) + low-dim Gaussian noise
 #     (+ colour jitter for DP-image; images keep the last 2 frames)
 'V1':{'obs_h':8,'low_noise':.02,'color_jitter':True},
 # V2: longer prediction / execution chunk (3.2 s predicted, 1.6 s executed)
 'V2':{'pred_h':32,'act_h':16},
 # ---- v4 (evidence/v4/dp/VARIANTS.md) ----
 # V2c: V2 trained longer - resumed from the v3 V2 last.pt (stopped by the 220-min time cap, not
 #      converged) with the same config / schedule / data, until the convergence rule or the v4 time cap
 'V2c':{'pred_h':32,'act_h':16},
 # P2: additional variant "DP + perturbed demos": V2 config, initialised from the selected v3
 #     DP-image V2 best@69k (its normalisers kept), fine-tuned on the 200 demos + the SM demos
 #     recorded in S2-class disturbed scenes (dev seeds 25000+); fresh cosine schedule over `iters`
 # V3 (DP-state): V0 config, more demos (200 v3 demos + the v4 extra demos, seeds 20213+ in order,
 #     same frozen recorder); trained from scratch with the v3 schedule / convergence rule
 'V3':{},
 'P2':{'pred_h':32,'act_h':16,'iters':40000,'min_iters':5000},
}

def config(model,variant):
    if variant not in VARIANTS:raise KeyError(variant)
    c=dict(BASE);c.update(MODEL[model]);c.update(VARIANTS[variant]);c['model']=model;c['variant']=variant
    return c

def low_index(c):
    if c['low_index'] is None:return list(range(OBS_DIM))
    if c['low_index']=='no_prev_cmd':return [i for i in range(OBS_DIM) if not PREV_CMD_SLICE.start<=i<PREV_CMD_SLICE.stop]
    return list(c['low_index'])
