"""v3 scene randomisation and test-scenario definitions (single source of truth).

All randomisation is a deterministic function of the integer seed. Every
scene sets knife_contact_always=1 (same knife-tissue physics for every method).

Seed ranges (disjoint; see evidence/v3/PREREGISTRATION.md once committed):
  demos (SM recordings for DP training) 20000-29999
  DP validation (checkpoint selection)  30000-30999
  development / tuning                  40000-49999 (and the v2 tuning seeds 1000-1999)
  formal tests                          70000-79999 (S1 70000+, S2 71000+, S3 72000+)
"""
import numpy as np

TRAIN_MESHES=('fillet_v1','fillet_s1','fillet_s2')
TRAIN_RANGES={'fl_scale_x':(.95,1.15),'fl_scale_y':(.95,1.15),'fl_scale_z':(.95,1.15),
              'tissue_friction':(.6,1.0),'fl_k':(20.,30.)}
TRAIN_FIXED={'position_jitter':.010,'yaw_jitter':.15,'knife_contact_always':1}

def _rng(seed,stream):return np.random.default_rng([int(seed),int(stream)])

def train_overrides(seed):
    """In-distribution scene (training demos, DP validation, S1)."""
    r=_rng(seed,1);o={'seed':int(seed),**TRAIN_FIXED,'fl_mesh':TRAIN_MESHES[int(r.integers(len(TRAIN_MESHES)))]}
    for k,(lo,hi) in TRAIN_RANGES.items():o[k]=float(r.uniform(lo,hi))
    return o

S2_KINDS=('slip_push','lens_occlusion','lateral_offset','shape_ood','stiffness_ood','slip_plus_occlusion')

def s2_overrides(kind,seed):
    """Disturbed / out-of-distribution scene: an in-distribution base scene
    (same seed) plus one declared perturbation."""
    o=train_overrides(seed);r=_rng(seed,2)
    if kind in ('slip_push','slip_plus_occlusion'):
        o.update(dist_push_start=float(r.uniform(13.,17.)),dist_push_duration=.2,dist_push_force=2.5)
    if kind in ('lens_occlusion','slip_plus_occlusion'):
        t0=o.get('dist_push_start',float(r.uniform(13.,16.)))
        o.update(dist_occlusion_start=t0+(.1 if kind=='slip_plus_occlusion' else 0.),dist_occlusion_duration=float(r.uniform(2.5,6.)))
    if kind=='lateral_offset':
        o['center_y']=float(r.choice([-1.,1.])*r.uniform(.025,.035))
    if kind=='shape_ood':
        s=float(r.uniform(1.2,1.3));o.update(fl_mesh='fillet_s3',fl_scale_x=s,fl_scale_y=s,fl_scale_z=s)
    if kind=='stiffness_ood':
        o['fl_k']=float(r.uniform(10.,12.5))
    if kind not in S2_KINDS:raise ValueError(kind)
    return o
