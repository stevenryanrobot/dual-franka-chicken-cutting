"""Evaluator-side vision_probe after the method has finished (V3_DESIGN §4.5, §8.4).

Method-independent. Uses only RGB-D of the perception camera ('top') and the
robots' own state, plus the SAME SkillExecutor.vision_probe() as the skills
(drag + markerless kerf rule, v2 thresholds unchanged):

    pre = posthoc.capture_pre(sim)                  # before the method acts (read-only)
    ... method runs; runner evaluates the oracle and saves it ...
    res['posthoc_probe'] = posthoc.probe_after(sim, pre, task)

probe_after (task == 'halves' only, otherwise {'status': 'SKIPPED'}):
 1. hold both arms at their MEASURED joint positions (removes any command
    offset, e.g. a DP pressing the knife into the meat);
 2. knife: straight vertical lift to >= table + 0.11 m on an IK + collision
    preflighted path (blocked / IK failure -> UNDETERMINED), then parked at
    its start pose side (+y); pad: lifted and parked at its start pose (-y);
 3. settle 1 s, unoccluded RGB-D view; the pre (unoccluded, start of episode)
    cut line is moved along its normal n by the observed displacement of the
    visible meat centroid (slip during the episode), surface/support heights
    from the new view;
 4. SkillExecutor.do_stabilize() presses on the support side (-n, pad side)
    of that line, then SkillExecutor.vision_probe() decides.
Any watchdog / IK / perception failure during the probe -> UNDETERMINED with
the reason. Scheduled test disturbances (push / lens occlusion) are disabled
for the duration of the probe (they belong to the method's episode).

The probe never changes the method's result: sim.rows and the peak-force
bookkeeping are restored afterwards (the probe's own samples are summarised in
the returned dict), and the oracle must already be evaluated and saved by the
runner. Oracle separation before and after the probe is reported
(graph_changed_by_probe) so a probe that altered the cut would be visible.
"""
from dataclasses import replace
import numpy as np
from ..simulation import SimulationError
from ..skills import SkillExecutor,seam_frame
from ..vision import Observation,ObservationError,observe_meat_points,estimate_fillet,fillet_line_surface

SAFE_Z=.11          # knife lift height above the board (as do_retract / do_recover)
PARK_KNIFE=(.16,.12)   # (y, z above board): the knife's start pose
PARK_PAD=(-.16,.20)    # (y, z above board): the pad's start pose
PROBE_SKILL_TASKS=('halves',)
_BOOK=('peak_force','peak_hold_force','peak_abs_z','physics_samples','max_lateral_error','contact_faults','cut_enabled')
_DIST=('dist_push_start','dist_occlusion_start','dist_knife_push_start')

def _visible(sim):
    pts=observe_meat_points(sim);return pts,pts[:,:2].mean(0)

def capture_pre(sim):
    """Unoccluded RGB-D observation before the method acts. Read-only:
    renders the 'top' camera, no physics step, no state change."""
    try:
        pts,c=_visible(sim)
        o=estimate_fillet(pts,float(sim.data.time),'rgbd',sim.cfg.fl_pad_offset)
    except ObservationError as e:
        return {'status':'FAILED','reason':str(e),'t':float(sim.data.time)}
    return {'status':'OK','t':float(sim.data.time),'observation':o.dump(),'visible_centroid_xy':c.tolist(),'visible_points':int(len(pts))}

def _oracle(sim):
    t=sim.tissue;return {'graph_separated_2x15':bool(t.separated),'broken_links':int(np.count_nonzero(t.damage>=1))}

def _straight_path_ok(sim,arm,p0,p1,n=12):
    seed=sim.data.qpos[arm.qidx].copy()
    for a in np.linspace(0,1,n)[1:]:
        q,ok=arm.solve(p0+a*(p1-p0),seed=seed)
        if not ok:return 'IK'
        bad=sim.check_pose(arm,q)
        if bad:return f'collision {bad[0]}'
        seed=q
    return None

def _summ(rows):
    if not rows:return {}
    f=np.array([r['force_norm'] for r in rows]);h=np.array([r['hold_force_norm'] for r in rows])
    return {'samples':len(rows),'t_start':rows[0]['t'],'t_end':rows[-1]['t'],'peak_knife_force_N':float(f.max()),'peak_hold_force_N':float(h.max()),
            'phases':sorted(set(r['phase'] for r in rows))}

def probe_after(sim,pre,task='halves'):
    if task not in PROBE_SKILL_TASKS:return {'status':'SKIPPED','vision_separated':None,'reason':f'task {task}: probe only for single-cut halves'}
    out={'status':'UNDETERMINED','vision_separated':None,'t_method_end':float(sim.data.time),'oracle_before':None}
    if not (np.all(np.isfinite(sim.data.qpos)) and np.all(np.isfinite(sim.data.qvel))):
        out['reason']='NONFINITE_STATE at method end';return out
    out['oracle_before']=_oracle(sim)
    if not pre or pre.get('status')!='OK':
        out['reason']='PRE_OBSERVATION_FAILED: '+str((pre or {}).get('reason'));return out
    c=sim.cfg;nrows=len(sim.rows);book={k:getattr(sim,k) for k in _BOOK};dist={k:getattr(c,k) for k in _DIST}
    steps=[];ex=None
    try:
        for k in _DIST:setattr(c,k,0.)
        sim.cut_enabled=False
        ex=SkillExecutor(sim,'rgbd','force');ex.holding=False
        for arm in (sim.left,sim.right):arm.command(sim.data.qpos[arm.qidx].copy())
        pre_o=Observation(**pre['observation']);d,n,_=seam_frame(pre_o)
        # 1) knife: vertical lift on a preflighted path, then park
        kp=sim.right.pose()[0];lift=np.array([kp[0],kp[1],max(kp[2],c.table_z+SAFE_Z)])
        if lift[2]>kp[2]+1e-4:
            why=_straight_path_ok(sim,sim.right,kp,lift)
            if why:raise SimulationError(f'POSTHOC_KNIFE_LIFT_BLOCKED: {why}')
            ex.move(sim.right,lift,duration=2.)
        steps.append({'knife_lifted_from_z':float(kp[2]-c.table_z)})
        park=np.array([c.center_x,PARK_KNIFE[0],c.table_z+max(PARK_KNIFE[1],lift[2]-c.table_z)])
        ex.move(sim.right,park,duration=2.);steps.append('knife_parked')
        # 2) pad: lift, then park at its start pose (out of the camera view)
        lp=sim.left.pose()[0];up=np.array([lp[0],lp[1],max(lp[2]+.04,c.table_z+PARK_PAD[1])])
        why=_straight_path_ok(sim,sim.left,lp,up)
        if why:raise SimulationError(f'POSTHOC_PAD_LIFT_BLOCKED: {why}')
        ex.move(sim.left,up,duration=1.5);ex.move(sim.left,[c.center_x,PARK_PAD[0],up[2]],duration=1.5);steps.append('pad_parked')
        for _ in range(round(1./ex.dt)):ex.tick('posthoc_settle')
        # 3) unoccluded view; pre line moved by the observed slip along n
        pts,cen=_visible(sim);shift=float((cen-np.array(pre['visible_centroid_xy']))@n)
        center=np.array(pre_o.center[:2])+shift*n
        surf=fillet_line_surface(pts,center,d)
        u=(pts[:,:2]-center)@n;off=pre_o.support_offset;pad=(u<-(off-.02))&(u>-(off+.02))
        sup=float(np.percentile(pts[pad,2],90)) if pad.sum()>=20 else surf
        line=replace(pre_o,center=center.tolist(),surface_z=surf,support_z=sup,timestamp=float(sim.data.time))
        out['line']={'center_xy':center.tolist(),'direction':pre_o.direction,'slip_shift_n_m':shift,
                     'post_visible_centroid_xy':cen.tolist(),'surface_z':surf,'support_z':sup}
        # 4) press on the support side and run the skill library's probe
        ex.observation=line;ex.line_obs=line
        steps.append('stabilize: '+ex.do_stabilize())
        decision,info=ex.vision_probe()
        out.update(status='OK',vision_separated=bool(decision),info=info,
                   thresholds={'verify_follow_ratio':c.verify_follow_ratio,'fl_verify_min_kerf_m':c.fl_verify_min_kerf,
                               'verify_probe_force_N':c.verify_probe_force,'verify_probe_distance_m':c.verify_probe_distance,
                               'fl_probe_drag_m':c.fl_probe_drag,'fl_probe_regrip_m':c.fl_probe_regrip})
    except (SimulationError,ObservationError,ValueError) as e:
        out['reason']=str(e)
    finally:
        for k,v in dist.items():setattr(c,k,v)
        probe_rows=sim.rows[nrows:];del sim.rows[nrows:]
        for k,v in book.items():setattr(sim,k,v)
        out['steps']=steps;out['probe_samples']=_summ(probe_rows);out['sim_seconds_probe']=float(sim.data.time)-out['t_method_end']
    if np.all(np.isfinite(sim.data.qpos)):
        out['oracle_after']=_oracle(sim);out['graph_changed_by_probe']=out['oracle_after']!=out['oracle_before']
    return out
