from dataclasses import dataclass,asdict,replace
import time
import numpy as np
import mujoco as mj
from .control import Admittance
from .simulation import SimulationError
from .vision import observe,observe_marker_points,observe_meat_points,ObservationError,fillet_line_surface

def rot_z(a):
    c,s=np.cos(a),np.sin(a);return np.array([[c,-s,0.],[s,c,0.],[0.,0.,1.]])

def kerf_widths(pts,center,d,n,half=.03,segments=3):
    """Widest empty band (along n, within |n|<half of the cut line) of the
    visible meat points, in equal segments along the cut line."""
    u=(pts[:,:2]-center)@d;v=(pts[:,:2]-center)@n;m=np.abs(v)<half
    lo,hi=np.percentile(u[m],[5,95]);E=np.linspace(lo,hi,segments+1);out=[]
    for k in range(segments):
        vv=np.sort(v[m&(u>=E[k])&(u<E[k+1])])
        if len(vv)<10:raise ObservationError('OBSERVATION_UNCERTAIN: cut line segment not visible during probe')
        out.append(float(np.max(np.diff(vv))))
    return out

def seam_frame(o,align_yaw=True):
    """Unit seam direction d and in-plane normal n (xy, world) of an observation.

    align_yaw=False is an ablation: the knife/support ignore the observed seam
    direction and use world x (the original prototype behaviour).
    """
    d=np.array([o.direction[0],o.direction[1]],dtype=float) if align_yaw else np.array([1.,0.])
    d/=np.linalg.norm(d)
    return d,np.array([-d[1],d[0]]),float(np.arctan2(d[1],d[0]))

PAD_R=np.diag([-1.,-1.,1.])

# ---------------------------------------------------------------- v3 S3: parameterised cut line
# Perception-only geometry of the meat along the observed long axis (the
# in-plane normal n of the default cut line; +n points to world +y, the right
# arm side; the "left end" is the -n / world -y end, the left-arm side).
GAP_MIN=.003          # empty band along the long axis counted as a visible gap (m)
MIN_SUPPORT_LEN=.045  # meat needed on the support side of a line for the pad (m)
MIN_PAD_OFFSET=.030   # closest pad centre to a parameterised line (pad edge 10 mm from the cut)
END_BAND=.015         # band at each end used for the end thickness (m)

def _axis_extent(u,k=10,tol=.003):
    """Robust min/max of the projected points: the outermost point that has
    k neighbours within tol (ignores isolated stray pixels)."""
    us=np.sort(u);k=min(k,len(us)-1);i=np.nonzero(us[k:]-us[:-k]<tol)[0]
    if len(i)==0:return float(us[0]),float(us[-1])
    return float(us[i[0]]),float(us[i[-1]+k])

def meat_axis_geometry(pts,o,table_z):
    """RGB-D geometry along the observed long axis (no simulator truth).

    Returns the frame (c,d,n), the extent lo/hi (along n, from c), and a JSON
    summary for the planner: end points, length, end thicknesses, visible gaps.

    Fractions (cut_position, gap positions) are measured along the MEAT: the
    visible gaps (open kerfs of earlier cuts, >= 3 mm) are left out of the
    length. After a verified cut the kerf is open and verify has dragged the
    pad-side piece ~10 mm away, so fractions of the full extent drift (dev
    seed 40300, I1: second line at 2/3 of the extent landed 11.7 mm right of
    2/3 of the meat)."""
    d,n,_=seam_frame(o);c=np.array(o.center,float)
    u=(pts[:,:2]-c)@n;lo,hi=_axis_extent(u);L=hi-lo
    def thick(m):return float(np.percentile(pts[m,2],90)-table_z) if m.sum()>=10 else None
    hist,edges=np.histogram(u,bins=max(1,int(np.ceil(L/.001))),range=(lo,hi))
    gaps_u=[];run=0
    for j,h in enumerate(list(hist)+[1]):
        if h==0:run+=1;continue
        if run*L/len(hist)>=GAP_MIN:gaps_u.append((float(edges[j-run]),float(edges[j])))
        run=0
    Lm=L-sum(b-a for a,b in gaps_u)
    def meat_s(x):return (x-lo)-sum(min(b,x)-a for a,b in gaps_u if x>a)
    gaps=[{'at_frac':round(float(meat_s(a)/Lm),3),'width_m':round(float(b-a),4)} for a,b in gaps_u]
    left=c+lo*n;right=c+hi*n
    summary={'long_axis_left_end_xy_m':[round(float(x),4) for x in left],'long_axis_right_end_xy_m':[round(float(x),4) for x in right],
             'long_axis_length_m':round(float(L),4),'meat_length_m':round(float(Lm),4),
             'left_end_thickness_m':thick(u<lo+END_BAND),'right_end_thickness_m':thick(u>hi-END_BAND),
             'visible_gaps':gaps,'note':('left end = world -y (left-arm / support side by default); fractions are measured from the left end '
                                         'along the meat, visible gaps (open cuts) excluded: meat_length_m = length without the gaps')}
    for k in ('left_end_thickness_m','right_end_thickness_m'):
        if summary[k] is not None:summary[k]=round(summary[k],4)
    return {'obs':o,'c':c,'d':d,'n':n,'lo':lo,'hi':hi,'u':u,'pts':pts,'gaps_u':gaps_u,'meat_len':Lm,'summary':summary}

def frac_to_u(g,frac):
    """Axis coordinate of fraction `frac` of the meat length (gaps excluded) from the left end."""
    s=float(frac)*g['meat_len'];x=g['lo']
    for a,b in g.get('gaps_u',[]):
        if x+s<=a:break
        s-=a-x;x=b
    return x+s

def line_at_fraction(g,frac,pad_offset,table_z,band=.01,pad_half=.02):
    """Observation of a cut line across the long axis at `frac` (0..1 from the
    left end) of the observed extent, chord-centred like estimate_fillet. The
    support pad goes on the larger (visible volume) side of the piece that the
    line crosses: support_offset>0 -> pad on the -n (left) side as in the
    default, <0 -> pad on the +n (right) side.

    Support side: the left-arm (-n) side whenever the part of the crossed piece
    on that side is at least MIN_SUPPORT_LEN long. Putting the pad on the +n
    side makes the left arm reach across the cut line and the knife path then
    collides with it (development seed 40300, align(1/3): PLAN_FAILED
    left_arm_1/knife_blade), so "pad on the larger piece" is not used; the
    piece volumes are still reported.
    Pad centre distance: clip(support length / 2, MIN_PAD_OFFSET, pad_offset),
    so on a short support piece the pad sits on the middle of the piece. Dev
    seed 40300, I2 (~53 mm piece): 40 mm (pad over the end) and 38 mm both
    gave a verify false negative (kerf 0.3 mm, pad slid instead of dragging)
    and 7-9.5 mm cut error (meat slid in the cut); 30 mm gave a correct
    verify and 1.3 mm."""
    c,d,n,u,pts=g['c'],g['d'],g['n'],g['u'],g['pts'];uf=frac_to_u(g,frac)
    m=np.abs(u-uf)<band
    if m.sum()<20:raise ObservationError('OBSERVATION_UNCERTAIN: requested cut line region not visible')
    al=(pts[m,:2]-c)@d;a,b=np.percentile(al,[1,99]);center=c+uf*n+.5*(a+b)*d
    surface=float(np.percentile(pts[m,2],90))
    # piece crossed by the line: between the nearest visible gaps on either side
    left_b=g['lo'];right_b=g['hi']
    for a_,b_ in g['gaps_u']:
        if b_<=uf:left_b=max(left_b,b_)
        if a_>=uf:right_b=min(right_b,a_)
    h=np.maximum(pts[:,2]-table_z,0.)
    vl=float(h[(u>=left_b)&(u<uf)].sum());vr=float(h[(u>uf)&(u<=right_b)].sum())
    side=1. if uf-left_b>=MIN_SUPPORT_LEN else -1.
    slen=float(uf-left_b) if side>0 else float(right_b-uf)
    pad_offset=float(np.clip(slen/2,MIN_PAD_OFFSET,pad_offset))
    uu=(pts[:,:2]-center)@n*side
    pm=(uu<-(pad_offset-pad_half))&(uu>-(pad_offset+pad_half))
    support=float(np.percentile(pts[pm,2],90)) if pm.sum()>=20 else surface
    return replace(g['obs'],center=[float(center[0]),float(center[1])],surface_z=surface,support_offset=float(side*pad_offset),support_z=support),\
        {'cut_position':float(frac),'support_side':'left' if side>0 else 'right','piece_volume_left':vl,'piece_volume_right':vr,
         'support_side_length_m':slen,'pad_offset_m':pad_offset,
         # crossed piece along n relative to the line, bounded at the middle of the neighbouring visible gaps
         'piece_from_m':float(max([.5*(a_+b_) for a_,b_ in g['gaps_u'] if b_<=uf],default=-np.inf)-uf),
         'piece_to_m':float(min([.5*(a_+b_) for a_,b_ in g['gaps_u'] if a_>=uf],default=np.inf)-uf)}

@dataclass
class SkillResult:
    skill: str
    status: str
    detail: str
    sim_time: float
    state: str
    def dump(self):return asdict(self)

class SkillExecutor:
    ALLOWED={
        'READY':{'observe','abort'},'OBSERVED':{'stabilize','observe','abort'},
        'STABILIZED':{'align','observe','release','abort'},'ALIGNED':{'cut','retract','abort'},
        'CUT_DONE':{'retract','abort'},'RETRACTED':{'verify','observe','release','abort'},
        'VERIFIED':{'release','observe','abort'},'PAUSED':{'abort'},
        'COMPLETE':set(),'ABORTED':set()}

    def __init__(self,sim,vision='oracle',controller='force',frame_callback=None,frame_every=None):
        self.sim=sim;self.c=sim.cfg;self.vision=vision;self.controller=controller
        self.state='READY';self.executed_line=None;self.observation=None;self.holding=False;self.hold_ref=None;self.hold_rot=None
        self.dt=1/self.c.control_hz;self.substeps=max(1,round(self.dt/self.c.dt));self.dt=self.substeps*self.c.dt
        self.hold=Admittance(self.c.hold_force,self.c.hold_gain,.004,.004,self.c.filter_tau)
        self.feed=Admittance(self.c.target_force,self.c.force_gain,self.c.feed_limit,self.c.retract_limit,self.c.filter_tau)
        self.callback=frame_callback;self.tick_count=0;self.events=[];self.verified=False;self.observation_log=[]
        self.frame_every=frame_every or max(1,self.c.control_hz//self.c.camera_hz);self.current_skill=None
        self.verify_log=[];self.phase='idle';self.fault=None;self.recoverable=False;self.recoveries=0;self.recover_log=[]
        self.start_time=float(sim.data.time)
        # v3 S3 (parameterised line / several cuts); unused on the default path
        self.geometry=None;self.cut_index=0;self.cut_position=None;self.cut_plan=None;self.retry_pass=False;self.cuts_log=[]
        # start poses of both tools (the first observe sees the meat unoccluded from them); read only
        self.start_pose={a:getattr(sim,a).pose()[0].copy() for a in ('left','right')} if hasattr(getattr(sim,'left',None),'pose') else None

    def snapshot(self):
        return {'state':self.state,'allowed_skills':sorted(self.allowed()),'fault':self.fault,
                'observation':self.observation.dump() if self.observation else None,
                'force_z_N':float(self.sim.contact_force(self.sim.right,False)[2]),
                'hold_force_z_N':float(self.sim.contact_force(self.sim.left,False)[2]),
                'recent_results':[e.dump() for e in self.events[-5:]],'verification_mode':self.verification_mode,
                'meat_geometry':self.geometry['summary'] if self.geometry else None,
                'cut_plan':{'cut_number':self.cut_index+1,'cuts_verified_separated':sum(1 for c in self.cuts_log if c.get('verified')),
                            'current_line_cut_position':self.cut_position,
                            'support_side':None if self.line_obs_side() is None else ('left' if self.line_obs_side()>0 else 'right')}}

    def line_obs_side(self):
        o=getattr(self,'line_obs',None)
        if o is None:return None
        return 1. if o.support_offset>=0 else -1.

    # Faults after which an explicit, verified recovery may be attempted.
    # Anything else (collision, overload, joint limit, non-finite state,
    # timeout, planning failure) stays PAUSED until abort: no blind motion.
    RECOVERABLE=('OBSERVATION_UNCERTAIN','TISSUE_SLIP','LATERAL_DEVIATION')

    def allowed(self):
        allowed=set(self.ALLOWED[self.state])
        if self.state=='PAUSED' and self.recoverable and self.recoveries<self.c.max_recoveries:allowed.add('recover')
        return allowed

    @property
    def verification_mode(self):
        return 'vision_probe' if self.vision=='rgbd' else 'oracle_graph'

    def guard(self):
        s=self.sim
        if s.data.time-self.start_time>self.c.max_episode_time:raise SimulationError('EPISODE_TIMEOUT')
        if np.linalg.norm(s.contact_force(s.right,False))>self.c.max_force:raise SimulationError('KNIFE_OVERLOAD')
        if np.linalg.norm(s.contact_force(s.left,False))>self.c.max_hold_force:raise SimulationError(f'HOLD_OVERLOAD:{s.contact_force(s.left,False).tolist()}')
        bad=s.forbidden_contacts()
        if bad:raise SimulationError(f'FORBIDDEN_CONTACT:{bad[0]}')
        for arm in (s.left,s.right):
            q=s.data.qpos[arm.qidx]
            if np.any(q<arm.low-.03) or np.any(q>arm.high+.03):raise SimulationError('JOINT_LIMIT')

    def tick(self,phase,update_hold=True):
        if self.holding and update_hold:
            f=float(self.sim.contact_force(self.sim.left)[2]);v=self.hold.update(f,self.dt)
            self.hold_ref[2]=np.clip(self.hold_ref[2]-v*self.dt,self.c.table_z+.012,self.c.table_z+.08)
            if not self.sim.left.servo(self.hold_ref,self.hold_rot):raise SimulationError('HOLD_IK_FAILED')
        for _ in range(self.substeps):
            self.sim.step()
            if np.linalg.norm(self.sim.contact_force(self.sim.right,False))>self.c.max_force:raise SimulationError('KNIFE_OVERLOAD')
            if np.linalg.norm(self.sim.contact_force(self.sim.left,False))>self.c.max_hold_force:raise SimulationError('HOLD_OVERLOAD')
        self.guard();self.sim.record(phase);self.tick_count+=1
        self.phase=phase
        if self.callback and self.tick_count%self.frame_every==0:self.callback(self.sim)

    def commanded_pose(self,arm):
        d=arm.plan_data;d.qpos[:]=self.sim.data.qpos;d.qpos[arm.qidx]=self.sim.data.ctrl[arm.aidx]
        mj.mj_forward(self.sim.model,d);return d.site_xpos[arm.site].copy()

    def commanded_yaw(self,arm):
        self.commanded_pose(arm);M=arm.plan_data.site_xmat[arm.site].reshape(3,3)
        return float(np.arctan2(M[1,0],M[0,0]))

    def move(self,arm,target,duration=None,rotation=None):
        # Bumpless transfer: start from the last joint COMMAND (not the measured
        # joints), so switching skills does not step the position servo by
        # the current tracking error (that step was a dt-dependent wrist-force
        # spike at the end of the cut).
        q0=self.sim.data.ctrl[arm.aidx].copy();d=arm.plan_data;d.qpos[:]=self.sim.data.qpos;d.qpos[arm.qidx]=q0
        mj.mj_forward(self.sim.model,d);start=d.site_xpos[arm.site].copy();current=d.site_xmat[arm.site].reshape(3,3).copy()
        target=np.asarray(target,dtype=float)
        # Default: keep the tool's current orientation (e.g. a yawed knife).
        rotation=current if rotation is None else rotation
        n=max(10,int(np.linalg.norm(target-start)/.008)+1);qs=[q0]
        for a in np.linspace(0,1,n+1)[1:]:
            q,ok=arm.solve(start+a*(target-start),rotation,seed=qs[-1],max_iter=120)
            if not ok:raise SimulationError('PLAN_FAILED: IK')
            bad=self.sim.check_pose(arm,q)
            if bad:raise SimulationError(f'PLAN_FAILED: collision {bad[0]}')
            qs.append(q)
        qs=np.array(qs);duration=duration or max(1.,np.linalg.norm(target-start)/.065)
        steps=max(1,round(duration/self.dt))
        for j in range(1,steps+1):
            u=j/steps;u=10*u**3-15*u**4+6*u**5
            idx=min(int(u*n),n-1);f=u*n-idx;q=(1-f)*qs[idx]+f*qs[idx+1]
            arm.command(q);self.tick('move',update_hold=arm is not self.sim.left)
        for _ in range(20):self.tick('settle',update_hold=arm is not self.sim.left)
        if np.linalg.norm(arm.pose()[0]-target)>.006:raise SimulationError('TRACKING_ERROR')

    def execute(self,skill,cut_position=None):
        if skill not in self.allowed():
            r=SkillResult(skill,'REJECTED','Illegal state transition',float(self.sim.data.time),self.state)
            self.events.append(r);return r
        if cut_position is not None:
            bad=(skill!='align' or isinstance(cut_position,bool) or not isinstance(cut_position,(int,float))
                 or not np.isfinite(cut_position) or not 0.<=float(cut_position)<=1.)
            if bad:
                r=SkillResult(skill,'REJECTED','Illegal parameter: cut_position must be null, or a number in [0,1] for align only',
                              float(self.sim.data.time),self.state)
                self.events.append(r);return r
        self.current_skill=skill
        try:
            detail=getattr(self,'do_'+skill)() if cut_position is None else self.do_align(float(cut_position))
            status='OK'
        except (SimulationError,ObservationError,ValueError) as e:
            # Stop feeding immediately: the cutting loop is left and the
            # process zone is disabled at the current knife pose.
            self.sim.cut_enabled=False;detail=str(e);status='FAILED'
            self.fault=detail.split(':')[0];self.recoverable=self.fault in self.RECOVERABLE and skill!='recover'
            # Keep the support closed-loop only for recoverable perception /
            # slip faults; after collisions etc. nothing moves on its own.
            if not self.recoverable:self.holding=False
            self.state='PAUSED'
            # Keep the failing sample, not just the preceding safe tick.
            if np.all(np.isfinite(self.sim.data.qpos)):self.sim.record('failure')
        r=SkillResult(skill,status,detail,float(self.sim.data.time),self.state);self.events.append(r)
        return r

    def update_geometry(self,o):
        """Perception-only long-axis geometry for the planner / parameterised
        lines (fillet only). Extra RGB-D render; does not touch the physics."""
        if self.c.tissue_model!='fillet':return
        if self.vision=='rgbd':pts=observe_meat_points(self.sim)
        else:
            p,_=self.sim.nodes();pts=p[p[:,2]>np.percentile(p[:,2],40)]
        self.geometry=meat_axis_geometry(pts,o,self.c.table_z)
        # v4 A2: was this geometry seen with both tools out of the view (first observe of the episode,
        # or right after clear_view)? A recover / re-cut observe is not.
        self.geometry_clear=bool(getattr(self,'_view_clear',False));self._view_clear=False

    CLEAR_VIEW=True   # v4 A2 (dev ablation switch only)
    CLEAR_VIEW_VERSION=2   # 1: next-cut observe only; 2: also before a new parameterised line from an occluded view

    def clear_view(self):
        """v4 A2: before the observe that starts the next cut (several-cut
        instructions), move both tools back to their start poses, from which
        the first observe saw the meat unoccluded. Pad: straight up to the
        start height, then across; knife: up, then across (its own +y side).
        The meat is left free meanwhile (as in recover); stabilize re-places
        the pad. v3 left the pad on the piece just cut, so the observed long
        axis started at the pad (dev 40300, I1: 134 mm seen vs ~159 mm -> the
        2/3 line 11.6 mm off; round-1 S3 I1: 4 fails, 2nd cut 12-14 mm off).
        The v3 candidate (lift 6 cm, slide 6 cm) still occluded the thick end
        from the top camera (AG I3@40301: default line 14.2 mm off)."""
        if self.start_pose is None:return
        s=self.sim;hl=self.start_pose['left'];hr=self.start_pose['right']
        kp,_=s.right.pose()
        if kp[2]<hr[2]-.002:self.move(s.right,[kp[0],kp[1],hr[2]],duration=1.5)
        self.move(s.right,hr,duration=2.)
        self.holding=False;lp,_=s.left.pose()
        if lp[2]<hl[2]-.002:self.move(s.left,[lp[0],lp[1],hl[2]],duration=1.5)
        self.move(s.left,hl,duration=2.);self._view_clear=True

    def do_observe(self):
        new_cut=self.state=='VERIFIED'
        if self.state=='READY' or (self.state=='OBSERVED' and getattr(self,'geometry_clear',False)):self._view_clear=True
        if new_cut and self.CLEAR_VIEW and self.c.tissue_model=='fillet':self.clear_view()
        o=observe(self.sim,self.vision)
        if new_cut:
            # Next cut after a verified one (several-cut instructions): a fresh
            # line; the new cut must be verified again before release.
            self.cuts_log.append({'cut_number':self.cut_index+1,'cut_position':self.cut_position,'verified':True,'t':float(self.sim.data.time)})
            self.cut_index+=1;self.verified=False;self.executed_line=None;self.cut_position=None
        self.retry_pass=False
        try:self.update_geometry(o)
        except ObservationError:self.geometry=None;self.geometry_clear=False
        self._view_clear=False
        if self.c.tissue_model=='fillet' and self.state=='RETRACTED' and getattr(self,'executed_line',None) is not None:
            # Retry after an unverified cut: finish the cut that exists. Re-
            # estimating the line from the (possibly already separated) meat
            # gave a new parallel line ~14 mm away and cut off a strip (Isaac,
            # cut_w3). The meat was held in place since that cut.
            # Heights are refreshed (the meat was compressed by the press/probe):
            # surface along the line from the new view, support height from the
            # pad that is still pressing (own pose), else from the new view.
            L=self.executed_line
            if self.vision=='rgbd':pts=observe_meat_points(self.sim)
            else:
                p,_=self.sim.nodes();pts=p[p[:,2]>np.percentile(p[:,2],40)]
            try:surf=fillet_line_surface(pts,L.center,L.direction)
            except ObservationError:surf=o.surface_z
            sup=float(self.sim.left.pose()[0][2]) if self.holding else o.support_z
            self.observation=self.line_obs=replace(L,surface_z=surf,support_z=sup,timestamp=o.timestamp);self.state='OBSERVED'
            self.retry_pass=True
            return f'localized using {self.vision}; retry follows the executed cut line'
        self.observation=o;self.line_obs=o;self.state='OBSERVED';self.cut_position=None
        return f'localized using {self.vision}'

    def do_stabilize(self):
        f=self._place_support(self.observation)
        self.state='STABILIZED';return f'support force {f:.2f} N'

    def _place_support(self,o):
        _,n,yaw=seam_frame(o,self.c.align_yaw)
        xy=np.array(o.center)-o.support_offset*n;target=np.array([xy[0],xy[1],(o.surface_z if o.support_z is None else o.support_z)+.015])
        self.hold_rot=rot_z(yaw)@PAD_R
        if self.holding:
            # re-grasp: lift off first; moving the pressed pad sideways drags
            # the meat (it pulled a separated half back over the cut line)
            self.holding=False;lp,_=self.sim.left.pose()
            self.move(self.sim.left,[lp[0],lp[1],max(lp[2],target[2])+.01],duration=1.)
        self.move(self.sim.left,target,rotation=self.hold_rot);self.hold_ref=target.copy();self.holding=True
        for _ in range(round(4/self.dt)):self.tick('stabilize')
        f=self.sim.contact_force(self.sim.left,False)[2]
        if not .25<f<self.c.max_hold_force:raise SimulationError(f'SUPPORT_NOT_ESTABLISHED:{f:.3f}')
        return f

    def refresh_fillet_line(self):
        """Fillet: once the pad (and knife) occlude part of the meat the
        visible-centroid moves (~21 mm toward the tip with the pad on the
        thick side), so the cut line stays the one estimated before contact
        (self.line_obs, unoccluded). The new view only refreshes the surface
        height along that line and sets the reference for RELATIVE slip and
        lateral tracking (same occlusion in later views)."""
        if self.vision=='rgbd':pts=observe_meat_points(self.sim)
        else:
            p,_=self.sim.nodes();pts=p[p[:,2]>np.percentile(p[:,2],40)]
        now=observe(self.sim,self.vision);L=self.line_obs
        self.track_ref=np.array(now.center,float)
        self.observation=replace(L,surface_z=fillet_line_surface(pts,L.center,L.direction),timestamp=now.timestamp)

    def do_align(self,cut_position=None):
        if cut_position is not None:return self.align_at(cut_position)
        self.param_track=False
        if self.c.tissue_model=='fillet':self.refresh_fillet_line();o=self.observation
        else:
            # Re-observe after material compression to refresh surface height.
            self.observation=observe(self.sim,self.vision);o=self.observation
        _,_,yaw=seam_frame(o,self.c.align_yaw)
        # Knife plane follows the observed seam direction (yaw about z).
        self.move(self.sim.right,[o.center[0],o.center[1],o.surface_z+.025],rotation=rot_z(yaw))
        if self.c.tissue_model=='fillet':self.refresh_fillet_line()
        else:self.observation=observe(self.sim,self.vision)
        self.state='ALIGNED';return 'knife aligned'

    SMALL_PIECE_FRAC=.25

    def _excluded_side(self):
        """+1: exclude the -n (left) side of the line from tracking, -1: the +n
        (right) side, 0: track all visible meat (v2 behaviour). A side is
        excluded only when the crossed piece on it is small (< 25 % of the
        crossed volume, e.g. a tip trim): such a piece moves freely as it is
        cut off."""
        cp=self.cut_plan or {}
        vl,vr=cp.get('piece_volume_left'),cp.get('piece_volume_right')
        if not vl or not vr:return 0.
        if vl/(vl+vr)<self.SMALL_PIECE_FRAC:return 1.
        if vr/(vl+vr)<self.SMALL_PIECE_FRAC:return -1.
        return 0.

    def _support_points(self,pts,L):
        """Visible meat used for slip / lateral tracking on a parameterised line:
        only the piece the line crosses (pieces separated by earlier cuts are
        free and move: dev seed 40301, I3 second cut -> TISSUE_SLIP)."""
        _,n,_=seam_frame(L,self.c.align_yaw);d=(pts[:,:2]-np.array(L.center))@n
        cp=self.cut_plan or {}
        pts=pts[(d>cp.get('piece_from_m',-np.inf))&(d<cp.get('piece_to_m',np.inf))];d=(pts[:,:2]-np.array(L.center))@n
        side=self._excluded_side()
        if side==0.:return pts
        return pts[d>.008] if side>0 else pts[d<-.008]     # the other side, beyond the kerf band

    def _meat_points_now(self):
        if self.vision=='rgbd':return observe_meat_points(self.sim)
        p,_=self.sim.nodes();return p[p[:,2]>np.percentile(p[:,2],40)]

    def refresh_param_line(self):
        """Parameterised line: like refresh_fillet_line, but slip / lateral
        tracking ignores a SMALL piece being cut off (< 25 % of the crossed
        volume): it moves freely (tip trim, dev seed 40300: the whole-meat
        visible centroid moved > 12 mm -> repeated TISSUE_SLIP while the held
        meat moved ~7 mm). Otherwise all visible meat is tracked as in v2
        (tracking only one side changed the 1/3 cuts: kerf 0.8 mm, verify
        false negative; the pad side alone is hidden by the pad).
        If the line band is hidden after the pad is placed, the surface height
        from the unoccluded observe is kept (dev seed 40300, I1 second line)."""
        pts=self._meat_points_now();L=self.line_obs
        try:surf=fillet_line_surface(pts,L.center,L.direction);self.param_surface_fallback=False
        except ObservationError:surf=L.surface_z;self.param_surface_fallback=True
        sup=self._support_points(pts,L)
        if len(sup)<50:raise ObservationError('OBSERVATION_UNCERTAIN: tracked side of the line not visible')
        self.track_ref=sup[:,:2].mean(0)
        self.observation=replace(L,surface_z=surf,timestamp=float(self.sim.data.time))

    def align_at(self,frac):
        """align(cut_position): knife over a line across the observed long axis
        at `frac` of its extent from the left (-y) end. The support pad is
        re-placed next to the new line on the larger piece if it is not there
        already. On a re-cut pass (observe after NOT separated) a position
        within 0.05 of the executed cut follows the executed line exactly."""
        if self.c.tissue_model!='fillet':raise ValueError('cut_position requires the fillet model')
        s=self.sim
        if self.retry_pass and self.cut_position is not None and abs(frac-self.cut_position)<=.05:
            info={'cut_position':self.cut_position,'follows_executed_line':True}
        else:
            if self.CLEAR_VIEW and self.CLEAR_VIEW_VERSION>=2 and not getattr(self,'geometry_clear',False):
                # v4 A2: a NEW line must come from an unoccluded view. After a NOT-separated verify (re-cut observe)
                # or a recover, the pad / knife are over the meat; a new line from that geometry was 11.7 mm off
                # (dev 48004, I1 2/3 after a probe false negative; round-1 AG I1 72101 took the same path).
                self.clear_view();o0=observe(s,self.vision)
                try:self.update_geometry(o0)
                except ObservationError:self.geometry=None
                info0={'view_cleared_before_new_line':True}
            else:info0={}
            if self.geometry is None:raise ObservationError('OBSERVATION_UNCERTAIN: no long-axis geometry from the last observe')
            L,info=line_at_fraction(self.geometry,frac,self.c.fl_pad_offset,self.c.table_z)
            info.update(info0)
            self.line_obs=self.observation=L;self.cut_position=float(frac);self.executed_line=None;self.retry_pass=False
        o=self.line_obs;_,n,_=seam_frame(o,self.c.align_yaw)
        want=np.array(o.center)-o.support_offset*n
        moved=False
        if not self.holding or self.hold_ref is None or np.linalg.norm(self.hold_ref[:2]-want)>.005:
            # knife up, then parked on its own (+y) side beyond the new line, so
            # that neither the pad nor the knife crosses over the other arm (a
            # knife retracted over the previous cut crossed the left arm's
            # wrist on the way to a second line: dev seed 40300, I1 align(2/3))
            kp,_=s.right.pose()
            if kp[2]<self.c.table_z+.10:self.move(s.right,[kp[0],kp[1],self.c.table_z+.11],duration=1.5);kp,_=s.right.pose()
            park_y=min(o.center[1]+.12,.17)
            if kp[1]<park_y-.01:self.move(s.right,[kp[0],park_y,max(kp[2],self.c.table_z+.19)],duration=2.)
            f=self._place_support(o);moved=True
        self.cut_plan=info
        self.refresh_param_line();o=self.observation
        _,_,yaw=seam_frame(o,self.c.align_yaw)
        kp,_=s.right.pose();top=max(kp[2],o.surface_z+.06)
        self.move(s.right,[o.center[0],o.center[1],top],rotation=rot_z(yaw))
        self.move(s.right,[o.center[0],o.center[1],o.surface_z+.025],rotation=rot_z(yaw))
        self.refresh_param_line()
        self.param_track=True
        self.state='ALIGNED'
        return (f"knife aligned at cut_position {self.cut_position:.3f} of the observed long axis (from the left end); "
                f"support pad on the {'left' if o.support_offset>0 else 'right'} side"+(' (re-placed)' if moved else '')
                +('; follows the executed cut line' if info.get('follows_executed_line') else ''))

    EMBED_DEPTH=.004   # v4 A4: lateral seam tracking stops once the blade is this far below the observed surface

    def do_cut(self):
        # Fillet: with 2 mm clearance the bottom layer (links 1-4 mm above the
        # board) is squashed against the board instead of severed (seeds
        # 500/502/503); 0.5 mm reaches it. Legacy box keeps its fixed 2 mm.
        s=self.sim;o=self.observation
        bottom=self.c.table_z+(self.c.cut_bottom_clearance if self.c.tissue_model=='fillet' else .002)
        # Bumpless start: position reference = FK of the last joint command
        # (not the measured pose), and the knife yaw is slewed from the
        # commanded yaw to the re-observed seam yaw. A step here (~2 deg from
        # the post-align re-observation) gave a ~5 N inertial wrist spike on
        # the first cut tick, with no contact.
        ref=self.commanded_pose(s.right);yaw_cmd=self.commanded_yaw(s.right)
        d,n,yaw=seam_frame(o,self.c.align_yaw);R=rot_z(yaw);c0=np.array(o.center,dtype=float);lateral=0.
        # Preflight the whole descent and both saw extremes, with current support.
        seed=s.data.qpos[s.right.qidx].copy()
        for z in np.linspace(ref[2],bottom,24):
            for u in (-self.c.saw_amplitude,self.c.saw_amplitude):
                xy=c0+u*d;q,ok=s.right.solve([xy[0],xy[1],z],R,seed=seed)
                if not ok or s.check_pose(s.right,q):raise SimulationError('CUT_PLAN_FAILED')
                seed=q
        s.cut_enabled=True;on_bottom=0;engaged=False;lat_hold=0.
        for j in range(round(self.c.cut_timeout/self.dt)):
            if j%max(1,self.c.control_hz//self.c.camera_hz)==0 and getattr(self,'param_track',False):
                # parameterised line: track the held (support-side) piece (see refresh_param_line)
                sup=self._support_points(self._meat_points_now(),self.line_obs)
                if len(sup)<50:raise ObservationError('OBSERVATION_UNCERTAIN: tracked side of the line not visible')
                shift=float((sup[:,:2].mean(0)-self.track_ref)@n)*n
                latest=replace(self.line_obs,center=(np.array(self.line_obs.center)+shift).tolist(),surface_z=o.surface_z,timestamp=float(s.data.time))
                if abs(float((np.array(latest.center)-c0)@n))>.012:raise SimulationError('TISSUE_SLIP')
                o=latest;self.observation=latest
                self.observation_log.append(latest.dump())
            elif j%max(1,self.c.control_hz//self.c.camera_hz)==0:
                latest=observe(s,self.vision)
                if self.c.tissue_model=='fillet':
                    # relative to the same-occlusion reference view (see refresh_fillet_line)
                    shift=np.array(latest.center,float)-self.track_ref;shift=float(shift@n)*n
                    latest=replace(self.line_obs,center=(np.array(self.line_obs.center)+shift).tolist(),surface_z=o.surface_z,timestamp=latest.timestamp)
                if abs(float((np.array(latest.center)-c0)@n))>.012:raise SimulationError('TISSUE_SLIP')
                o=latest;self.observation=latest
                self.observation_log.append(latest.dump())
            # Visual seam tracking (along the seam normal) is rate limited
            # independently of normal force.
            target_lateral=float((np.array(o.center)-c0)@n)
            # v4 (A4): once the blade is embedded (reference below the observed
            # surface by EMBED_DEPTH) the lateral reference is frozen. An embedded
            # blade that follows the visible-meat shift drags the meat the same
            # way (~75 % of the knife motion), which shifts the view further:
            # positive feedback, 1 -> 12 mm in ~5 s -> repeated TISSUE_SLIP on the
            # large shape_ood fillets and the soft stiffness_ood ones, and the
            # chased blade ended on the pad (RECOVER_RETRACT_PATH_BLOCKED).
            # Diagnosed and tuned on dev seeds 47400-47411 (workers/v4/v4_w6_STATUS.md).
            # The slip / lateral-deviation gates below still use the observed
            # shift every frame (unchanged 12 mm / 8 mm thresholds).
            if not engaged and ref[2]<o.surface_z-self.EMBED_DEPTH:engaged=True;lat_hold=lateral
            if engaged:target_lateral=lat_hold
            lateral+=float(np.clip(target_lateral-lateral,-.015*self.dt,.015*self.dt))
            # Local controller sees wrist force, never the damage array.
            f=float(s.contact_force(s.right)[2])
            speed=self.feed.update(f,self.dt) if self.controller=='force' else self.c.feed_limit
            ref[2]=max(bottom,ref[2]-speed*self.dt)
            xy=c0+self.c.saw_amplitude*np.sin(2*np.pi*self.c.saw_hz*j*self.dt)*d+lateral*n
            # Rate-limit the in-plane reference (no step jumps if the
            # re-observed seam centre differs from the aligned knife pose).
            ref[:2]+=np.clip(xy-ref[:2],-.06*self.dt,.06*self.dt)
            dy=(yaw-yaw_cmd+np.pi)%(2*np.pi)-np.pi
            yaw_cmd+=float(np.clip(dy,-.3*self.dt,.3*self.dt))
            if not s.right.servo(ref,rot_z(yaw_cmd)):raise SimulationError('CUT_IK_FAILED')
            self.tick('cut')
            actual=s.right.pose()[0]
            err=abs(float((actual[:2]-np.array(o.center))@n))
            s.max_lateral_error=max(s.max_lateral_error,err)
            if err>self.c.max_lateral_error:raise SimulationError('LATERAL_DEVIATION')
            if ref[2]<=bottom+1e-6:on_bottom+=1
            if on_bottom*self.dt>=2.:break
        # Remember the line the BLADE actually cut (own knife pose, not the
        # observed centroid shift, which drifts once the halves part).
        L=self.line_obs;Ld,Ln,_=seam_frame(L,self.c.align_yaw);kxy=s.right.pose()[0][:2]
        self.executed_line=replace(L,center=(np.array(L.center)+float((kxy-np.array(L.center))@Ln)*Ln).tolist())
        s.cut_enabled=False;self.state='CUT_DONE';return 'bounded cutting stroke ended; separation still requires verification'

    def do_retract(self):
        self.sim.cut_enabled=False;p,_=self.sim.right.pose()
        self.move(self.sim.right,[p[0],p[1],max(p[2],self.c.table_z+.11)],duration=2.)
        self.state='RETRACTED';return 'knife clear'

    def do_verify(self):
        truth=self.sim.tissue.separated;truth_fraction=self.sim.tissue.broken_fraction
        if self.vision!='rgbd':
            # Explicit oracle verifier (development mode only).
            self.verified=truth
            self.verify_log.append({'t':float(self.sim.data.time),'mode':'oracle_graph','decision':truth,
                                    'graph_truth_separated':truth,'graph_truth_broken_fraction':truth_fraction})
            if self.verified:self.state='VERIFIED';return 'oracle_graph: all seam connections severed'
            self.state='RETRACTED';return 'oracle_graph: incomplete separation'
        decision,info=self.vision_probe()
        self.verified=decision
        # Ground truth is logged for offline evaluation (confusion matrix)
        # only; it is not part of the tool result returned to the planner.
        self.verify_log.append({'t':float(self.sim.data.time),'mode':'vision_probe','decision':decision,**info,
                                'graph_truth_separated':truth,'graph_truth_broken_fraction':truth_fraction})
        msg=(f"vision_probe: support half dragged {1000*abs(info['pad_dy_m']):.1f} mm, worst free-half marker segment followed "
             f"{1000*abs(info['marker_dy_m']):.1f} mm (|ratio| {info['follow_ratio']:.2f}, threshold {self.c.verify_follow_ratio:.2f})")
        if 'min_kerf_m' in info:
            msg=(f"vision_probe: pad dragged {1000*abs(info['pad_dy_m']):.1f} mm, free half followed {1000*abs(info['marker_dy_m']):.1f} mm "
                 f"(|ratio| {info['follow_ratio']:.2f} < {self.c.verify_follow_ratio:.2f}?), narrowest open kerf {1000*info['min_kerf_m']:.1f} mm "
                 f"(>= {1000*self.c.fl_verify_min_kerf:.1f}?)")
            if decision:self.state='VERIFIED';return msg+' -> free half independent and kerf open: separated'
            self.state='RETRACTED';return msg+' -> still connected: NOT separated'
        if decision:self.state='VERIFIED';return msg+' -> halves move independently: separated'
        self.state='RETRACTED';return msg+' -> halves still coupled: NOT separated'

    def vision_probe(self):
        """Light separation probe using only RGB-D and the robot's own state.

        With the knife retracted, the support pad presses its half harder and
        drags it away from the seam (along -n; fillet: cfg.fl_probe_drag, 20 mm
        since v4 A1, the pad slides on soft meat and 10 mm often left a
        through-cut kerf closed), then returns (box model only). The free half's markers are tracked in RGB-D before/after,
        split into three segments along the seam; the largest |follow ratio|
        of any segment decides, so one coupled end is not averaged away. If
        any seam connection survives, part of the free half is pulled along.
        Simulator truth is not used.
        """
        s=self.sim
        if not self.holding or self.hold_ref is None:raise SimulationError('VERIFY_REQUIRES_SUPPORT_CONTACT')
        # fillet: probe along the cut line that was actually cut (re-estimating
        # the frame from two separated halves is unnecessary and can fail).
        o=self.observation if (self.c.tissue_model=='fillet' and self.observation is not None) else observe(s,'rgbd')
        d,n,_=seam_frame(o)
        if o.support_offset<0:n=-n   # pad on the +n side (parameterised line): drag and track mirrored
        if self.c.tissue_model=='fillet':
            # Markerless: segmented chicken surface on the free (+n) side of
            # the observed cut line, beyond the kerf.
            def track():
                pts=observe_meat_points(s);return pts[((pts[:,:2]-np.array(o.center))@n)>.008]
        else:
            track=lambda:observe_marker_points(s)
        fl=self.c.tissue_model=='fillet'
        D=self.c.fl_probe_drag if (fl and self.c.fl_probe_drag>0) else self.c.verify_probe_distance
        if fl and self.c.fl_probe_regrip>0:
            # v4: re-press the pad closer to the executed line (more of the support
            # half is dragged rigidly; lifted first, see _place_support)
            self._place_support(replace(o,support_offset=float(np.sign(o.support_offset) or 1.)*self.c.fl_probe_regrip))
        before=track();pad0=s.left.pose()[0];old_target=self.hold.target
        self.hold.target=self.c.verify_probe_force;kerf_frames=[]
        try:
            for _ in range(round(1./self.dt)):self.tick('probe_press')
            if self.c.tissue_model=='fillet':
                # soft meat: the pad must actually reach the probe force before
                # dragging, otherwise it slides over the meat (bounded wait)
                for _ in range(round(2./self.dt)):
                    if s.contact_force(s.left,False)[2]>=.9*self.c.verify_probe_force:break
                    self.tick('probe_press')
            base=self.hold_ref[:2].copy();m=round(1.5/self.dt)
            for j in range(m):
                self.hold_ref[:2]=base-D*min(1.,(j+1)/(.7*m))*n;self.tick('probe_drag')
            for _ in range(round((self.c.fl_probe_hold if fl else .3)/self.dt)):self.tick('probe_settle')
            after=track();pad1=s.left.pose()[0]
            full_after=observe_meat_points(s) if fl else None
            if fl and self.c.fl_probe_frames>0:
                # v4: kerf on further camera frames while the drag is held (optionally
                # with the pad unloaded); per-segment widest opening is kept
                if self.c.fl_probe_unload>0:self.hold.target=self.c.fl_probe_unload
                for _ in range(int(self.c.fl_probe_frames)):
                    for _ in range(max(1,round(1./self.c.camera_hz/self.dt))):self.tick('probe_settle')
                    try:kerf_frames.append(kerf_widths(observe_meat_points(s),np.array(o.center),d,n))
                    except ObservationError:pass
            if self.c.tissue_model!='fillet':
                for j in range(m):
                    self.hold_ref[:2]=base-D*(1-min(1.,(j+1)/(.7*m)))*n;self.tick('probe_return')
            # fillet: no return stroke. Pushing back at the probe force shoved
            # the support piece ~14 mm toward (past) the cut, closing the kerf
            # and putting it under the old cut line; the piece stays where the
            # drag left it (cut kept open).
        finally:
            self.hold.target=old_target
        for _ in range(round(.5/self.dt)):self.tick('probe_settle')
        pad_dn=float((pad1-pad0)[:2]@n)
        if abs(pad_dn)<.5*D:raise SimulationError(f'VERIFY_PROBE_FAILED: pad moved {pad_dn:.4f} m')
        ref=np.median(before[:,:2],axis=0)
        ub=(before[:,:2]-ref)@d;ua=(after[:,:2]-ref)@d;nb=(before[:,:2]-ref)@n;na=(after[:,:2]-ref)@n
        # Equal-count segments along the seam (robust to stray pixels).
        edges=np.r_[-np.inf,np.percentile(ub,[100/3,200/3]),np.inf];follow=[];shift=[]
        for k in range(3):
            lo,hi=edges[k],edges[k+1]
            sb=(ub>=lo)&(ub<hi);sa=(ua>=lo)&(ua<hi)
            if sb.sum()<4 or sa.sum()<4:raise ObservationError('OBSERVATION_UNCERTAIN: marker segment not visible during probe')
            dn=float(np.median(na[sa])-np.median(nb[sb]));shift.append(dn);follow.append(dn/pad_dn)
        if self.c.tissue_model!='fillet':self.observation=observe(s,'rgbd')
        worst=float(np.max(np.abs(follow)))
        info={'pad_dy_m':pad_dn,'marker_dy_m':shift[int(np.argmax(np.abs(follow)))],
              'follow_ratio':worst,'segment_follow_ratios':follow,'segment_shift_m':shift}
        decision=bool(worst<self.c.verify_follow_ratio)
        if self.c.tissue_model=='fillet':
            # Second, independent cue (fillet): with the support half dragged,
            # a through-cut leaves an open kerf along the WHOLE cut line; any
            # surviving connection pulls the faces shut there. The pad can
            # slide on soft meat, so "the free half did not follow" alone is
            # not proof (it also happens when the drag barely moved the
            # anchored support half).
            kerf=kerf_widths(full_after,np.array(o.center),d,n)
            if kerf_frames:
                info['segment_kerf_first_m']=kerf;info['kerf_frames_m']=kerf_frames
                kerf=[float(x) for x in np.max(np.array([kerf]+kerf_frames),axis=0)]
            info['segment_kerf_m']=kerf;info['min_kerf_m']=float(np.min(kerf))
            decision=decision and float(np.min(kerf))>=self.c.fl_verify_min_kerf
        return decision,info

    def do_release(self):
        self.holding=False;p,_=self.sim.left.pose()
        self.move(self.sim.left,[p[0],p[1],p[2]+.05],duration=2.)
        self.state='COMPLETE' if self.verified else 'ABORTED'
        return 'support released'

    def do_recover(self):
        """Explicit recovery after a vision loss or slip during a skill.

        1) feed already stopped (cut disabled when the fault was raised);
        2) confirm the knife withdrawal path (IK + collision preflight of the
           whole straight retreat; refuse to move if blocked);
        3) withdraw the knife; 4) re-observe with RGB-D (bounded attempts while
        the support keeps holding); 5) release and re-establish support at the
        newly observed pose. Ends in STABILIZED so align/cut can resume.
        """
        s=self.sim;fault=self.fault;self.recoveries+=1;log={'fault':fault,'t_start':float(s.data.time)}
        s.cut_enabled=False
        p,_=s.right.pose();target=np.array([p[0],p[1],max(p[2],self.c.table_z+.11)])
        seed=s.data.qpos[s.right.qidx].copy()
        for a in np.linspace(0,1,12)[1:]:
            q,ok=s.right.solve(p+a*(target-p),seed=seed)
            if not ok:raise SimulationError('RECOVER_RETRACT_PATH_BLOCKED: IK')
            bad=s.check_pose(s.right,q)
            if bad:raise SimulationError(f'RECOVER_RETRACT_PATH_BLOCKED: {bad[0]}')
            seed=q
        log['retract_path']='confirmed'
        self.move(s.right,target,duration=2.)
        # Park the knife higher and toward its own (+y) side so that the
        # support arm can re-grasp a displaced tissue without crossing it.
        # move() preflights IK and collisions for the whole path.
        self.move(s.right,target+np.array([0.,.12,.08]),duration=2.);log["knife_parked"]=True
        if self.c.tissue_model=='fillet':
            # Lift the pad clear of the camera view before re-observing: with
            # the pad on the meat the visible centroid is biased (see
            # refresh_fillet_line). The meat is left free while the knife is parked.
            self.holding=False;lp,_=s.left.pose()
            L0=getattr(self,'line_obs',None)
            if L0 is None:n0=np.array([0.,1.])   # fault before any line was observed (previously an AttributeError)
            else:
                _,n0,_=seam_frame(L0,self.c.align_yaw)
                if L0.support_offset<0:n0=-n0
            self.move(s.left,[lp[0],lp[1],lp[2]+.06],duration=1.5)
            self.move(s.left,[lp[0]-.06*n0[0],lp[1]-.06*n0[1],lp[2]+.06],duration=1.5);log['pad_cleared']=True
        observation=None
        for attempt in range(self.c.recover_observe_attempts):
            try:
                observation=observe(s,self.vision);break
            except ObservationError as e:
                log.setdefault('observe_failures',[]).append(str(e))
                for _ in range(round(1./self.dt)):self.tick('recover_wait')
        if observation is None:raise SimulationError('RECOVER_FAILED: OBSERVATION_UNCERTAIN persists after retreat')
        self.observation=observation;self.line_obs=observation;self.executed_line=None;log['observe_attempts']=attempt+1
        self.cut_position=None;self.retry_pass=False
        try:self.update_geometry(observation)
        except ObservationError:self.geometry=None
        # Re-grasp: lift the pad, then press again at the re-observed pose.
        self.holding=False;lp,_=s.left.pose()
        self.move(s.left,[lp[0],lp[1],lp[2]+.02],duration=1.)
        o=observation;_,n,yaw=seam_frame(o,self.c.align_yaw);xy=np.array(o.center)-o.support_offset*n
        target=np.array([xy[0],xy[1],(o.surface_z if o.support_z is None else o.support_z)+.015]);self.hold_rot=rot_z(yaw)@PAD_R
        self.move(s.left,target,rotation=self.hold_rot);self.hold_ref=target.copy();self.holding=True
        self.hold.filtered=0.;self.hold.velocity=0.
        for _ in range(round(4.5/self.dt)):self.tick('recover_stabilize')
        f=s.contact_force(s.left,False)[2]
        if not .25<f<self.c.max_hold_force:raise SimulationError(f'RECOVER_FAILED: SUPPORT_NOT_ESTABLISHED:{f:.3f}')
        self.feed.filtered=0.;self.feed.velocity=0.
        log['t_end']=float(s.data.time);log['support_force_N']=float(f);self.recover_log.append(log)
        self.fault=None;self.recoverable=False;self.state='STABILIZED'
        return f'recovered from {fault}: knife withdrawn on a checked path, re-observed (attempt {attempt+1}), support re-established at {f:.2f} N'

    def do_abort(self):
        self.sim.cut_enabled=False;self.holding=False;self.state='ABORTED'
        # No blind retreat after a collision. Keep current joint targets; stop
        # the episode clock and let the operator inspect saved state.
        return 'episode halted'
