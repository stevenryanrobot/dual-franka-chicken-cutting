from dataclasses import dataclass,asdict
import time
import numpy as np
from .control import Admittance
from .simulation import SimulationError
from .vision import observe,ObservationError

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
        'VERIFIED':{'release','abort'},'PAUSED':{'retract','abort'},
        'COMPLETE':set(),'ABORTED':set()}

    def __init__(self,sim,vision='oracle',controller='force',frame_callback=None):
        self.sim=sim;self.c=sim.cfg;self.vision=vision;self.controller=controller
        self.state='READY';self.observation=None;self.holding=False;self.hold_ref=None
        self.dt=1/self.c.control_hz;self.substeps=max(1,round(self.dt/self.c.dt));self.dt=self.substeps*self.c.dt
        self.hold=Admittance(self.c.hold_force,self.c.hold_gain,.004,.004,self.c.filter_tau)
        self.feed=Admittance(self.c.target_force,self.c.force_gain,self.c.feed_limit,self.c.retract_limit,self.c.filter_tau)
        self.callback=frame_callback;self.tick_count=0;self.events=[];self.verified=False;self.observation_log=[]
        self.start_time=float(sim.data.time)

    def snapshot(self):
        return {'state':self.state,'allowed_skills':sorted(self.ALLOWED[self.state]),
                'observation':self.observation.dump() if self.observation else None,
                'force_z_N':float(self.sim.contact_force(self.sim.right,False)[2]),
                'hold_force_z_N':float(self.sim.contact_force(self.sim.left,False)[2]),
                'recent_results':[e.dump() for e in self.events[-5:]],'verification_mode':'oracle_graph' }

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
            if not self.sim.left.servo(self.hold_ref):raise SimulationError('HOLD_IK_FAILED')
        for _ in range(self.substeps):
            self.sim.step()
            if np.linalg.norm(self.sim.contact_force(self.sim.right,False))>self.c.max_force:raise SimulationError('KNIFE_OVERLOAD')
            if np.linalg.norm(self.sim.contact_force(self.sim.left,False))>self.c.max_hold_force:raise SimulationError('HOLD_OVERLOAD')
        self.guard();self.sim.record(phase);self.tick_count+=1
        if self.callback and self.tick_count%max(1,self.c.control_hz//self.c.camera_hz)==0:self.callback(self.sim)

    def move(self,arm,target,duration=None):
        start,_=arm.pose();target=np.asarray(target,dtype=float)
        n=max(10,int(np.linalg.norm(target-start)/.008)+1);qs=[self.sim.data.qpos[arm.qidx].copy()]
        for a in np.linspace(0,1,n+1)[1:]:
            q,ok=arm.solve(start+a*(target-start),seed=qs[-1],max_iter=120)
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

    def execute(self,skill):
        if skill not in self.ALLOWED.get(self.state,set()):
            r=SkillResult(skill,'REJECTED','Illegal state transition',float(self.sim.data.time),self.state)
            self.events.append(r);return r
        try:
            detail=getattr(self,'do_'+skill)()
            status='OK'
        except (SimulationError,ObservationError,ValueError) as e:
            self.sim.cut_enabled=False;self.holding=False
            self.state='PAUSED';status='FAILED';detail=str(e)
            # Keep the failing sample, not just the preceding safe tick.
            if np.all(np.isfinite(self.sim.data.qpos)):self.sim.record('failure')
        r=SkillResult(skill,status,detail,float(self.sim.data.time),self.state);self.events.append(r)
        return r

    def do_observe(self):
        self.observation=observe(self.sim,self.vision);self.state='OBSERVED'
        return f'localized using {self.vision}'

    def do_stabilize(self):
        o=self.observation
        target=np.array([o.center[0],o.center[1]-.027,o.surface_z+.015])
        self.move(self.sim.left,target);self.hold_ref=target.copy();self.holding=True
        for _ in range(round(4/self.dt)):self.tick('stabilize')
        f=self.sim.contact_force(self.sim.left,False)[2]
        if not .25<f<self.c.max_hold_force:raise SimulationError(f'SUPPORT_NOT_ESTABLISHED:{f:.3f}')
        self.state='STABILIZED';return f'support force {f:.2f} N'

    def do_align(self):
        # Re-observe after material compression to refresh surface height.
        self.observation=observe(self.sim,self.vision);o=self.observation
        self.move(self.sim.right,[o.center[0],o.center[1],o.surface_z+.025])
        self.observation=observe(self.sim,self.vision)
        self.state='ALIGNED';return 'knife aligned'

    def do_cut(self):
        s=self.sim;o=self.observation;ref=s.right.pose()[0];center_x=o.center[0];bottom=self.c.table_z+.002
        initial_seam_y=o.center[1]
        # Preflight the whole descent and both saw extremes, with current support.
        seed=s.data.qpos[s.right.qidx].copy()
        for z in np.linspace(ref[2],bottom,24):
            for x in (center_x-self.c.saw_amplitude,center_x+self.c.saw_amplitude):
                q,ok=s.right.solve([x,o.center[1],z],seed=seed)
                if not ok or s.check_pose(s.right,q):raise SimulationError('CUT_PLAN_FAILED')
                seed=q
        s.cut_enabled=True;on_bottom=0
        for j in range(round(self.c.cut_timeout/self.dt)):
            if j%max(1,self.c.control_hz//self.c.camera_hz)==0:
                latest=observe(s,self.vision)
                if abs(latest.center[1]-initial_seam_y)>.012:raise SimulationError('TISSUE_SLIP')
                o=latest;self.observation=latest
                self.observation_log.append(latest.dump())
            # Visual seam tracking is rate limited independently of normal force.
            ref[1]+=float(np.clip(o.center[1]-ref[1],-.015*self.dt,.015*self.dt))
            # Local controller sees wrist force, never the damage array.
            f=float(s.contact_force(s.right)[2])
            speed=self.feed.update(f,self.dt) if self.controller=='force' else self.c.feed_limit
            ref[2]=max(bottom,ref[2]-speed*self.dt)
            ref[0]=center_x+self.c.saw_amplitude*np.sin(2*np.pi*self.c.saw_hz*j*self.dt)
            if not s.right.servo(ref):raise SimulationError('CUT_IK_FAILED')
            self.tick('cut')
            actual=s.right.pose()[0]
            s.max_lateral_error=max(s.max_lateral_error,abs(actual[1]-o.center[1]))
            if abs(actual[1]-o.center[1])>self.c.max_lateral_error:raise SimulationError('LATERAL_DEVIATION')
            if ref[2]<=bottom+1e-6:on_bottom+=1
            if on_bottom*self.dt>=2.:break
        s.cut_enabled=False;self.state='CUT_DONE';return 'bounded cutting stroke ended; separation still requires verification'

    def do_retract(self):
        self.sim.cut_enabled=False;p,_=self.sim.right.pose()
        self.move(self.sim.right,[p[0],p[1],max(p[2],self.c.table_z+.11)],duration=2.)
        self.state='RETRACTED';return 'knife clear'

    def do_verify(self):
        # Explicit oracle verifier. A vision-only separation verifier is not
        # claimed. Its truth is logged here but never used inside Cut control.
        self.verified=self.sim.tissue.separated
        if self.verified:self.state='VERIFIED';return 'oracle_graph: all seam connections severed'
        self.state='RETRACTED';return 'oracle_graph: incomplete separation'

    def do_release(self):
        self.holding=False;p,_=self.sim.left.pose()
        self.move(self.sim.left,[p[0],p[1],p[2]+.05],duration=2.)
        self.state='COMPLETE' if self.verified else 'ABORTED'
        return 'support released'

    def do_abort(self):
        self.sim.cut_enabled=False;self.holding=False;self.state='ABORTED'
        # No blind retreat after a collision. Keep current joint targets; stop
        # the episode clock and let the operator inspect saved state.
        return 'episode halted'
