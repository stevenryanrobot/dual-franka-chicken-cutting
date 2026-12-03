import numpy as np

class Admittance:
    def __init__(self,target,gain,vmax,vback,filter_tau=.04):
        self.target=target;self.gain=gain;self.vmax=vmax;self.vback=vback
        self.tau=filter_tau;self.filtered=0.;self.velocity=0.

    def update(self,force,dt):
        if not np.isfinite(force): raise ValueError("Non-finite force")
        self.filtered+=(1-np.exp(-dt/max(self.tau,1e-8)))*(force-self.filtered)
        desired=float(np.clip(self.gain*(self.target-self.filtered),-self.vback,self.vmax))
        # Limit reference acceleration to 0.1 m/s^2.
        self.velocity+=float(np.clip(desired-self.velocity,-.1*dt,.1*dt))
        return self.velocity

def orientation_error(desired,current):
    delta=desired@current.T
    theta=np.arccos(np.clip((np.trace(delta)-1)/2,-1.,1.))
    vee=np.array([delta[2,1]-delta[1,2],delta[0,2]-delta[2,0],delta[1,0]-delta[0,1]])/2
    if theta<1e-6:return vee
    if np.pi-theta<1e-5:
        vals,vecs=np.linalg.eigh((delta+delta.T)/2)
        return theta*vecs[:,np.argmax(vals)]
    return theta/np.sin(theta)*vee

class Arm:
    def __init__(self,model,data,prefix):
        import mujoco as mj
        self.mj=mj;self.model=model;self.data=data;self.prefix=prefix
        self.joints=[model.joint(f'{prefix}joint{i}').id for i in range(1,8)]
        self.qidx=np.array([model.jnt_qposadr[j] for j in self.joints])
        self.didx=np.array([model.jnt_dofadr[j] for j in self.joints])
        self.aidx=np.array([model.actuator(f'{prefix}actuator{i}').id for i in range(1,8)])
        self.site=model.site(f'{prefix}tcp').id
        self.body=model.body(f'{prefix}tool').id
        self.low=model.jnt_range[self.joints,0]+.015
        self.high=model.jnt_range[self.joints,1]-.015
        self.plan_data=mj.MjData(model)
        self.jacp=np.zeros((3,model.nv));self.jacr=np.zeros((3,model.nv))

    def pose(self):
        return self.data.site_xpos[self.site].copy(),self.data.site_xmat[self.site].reshape(3,3).copy()

    def solve(self,pos,rotation=None,seed=None,max_iter=120,tolerance=.001):
        """IK on private data; never teleports the executed robot."""
        d=self.plan_data;d.qpos[:]=self.data.qpos
        q=self.data.qpos[self.qidx].copy() if seed is None else np.array(seed).copy()
        R=(np.diag([-1.,-1.,1.]) if self.prefix=='left_' else np.eye(3)) if rotation is None else rotation
        for _ in range(max_iter):
            d.qpos[self.qidx]=q;self.mj.mj_forward(self.model,d)
            epos=np.asarray(pos)-d.site_xpos[self.site]
            erot=orientation_error(R,d.site_xmat[self.site].reshape(3,3))
            if np.linalg.norm(epos)<tolerance and np.linalg.norm(erot)<.025:
                return q,True
            self.mj.mj_jacSite(self.model,d,self.jacp,self.jacr,self.site)
            J=np.vstack([self.jacp[:,self.didx],.25*self.jacr[:,self.didx]])
            e=np.r_[epos,.25*erot]
            dq=J.T@np.linalg.solve(J@J.T+.002**2*np.eye(6),e)
            q=np.clip(q+np.clip(dq,-.12,.12),self.low,self.high)
        return q,False

    def command(self,q):
        if not np.all(np.isfinite(q)):raise ValueError('Non-finite joint target')
        self.data.ctrl[self.aidx]=np.clip(q,self.low,self.high)

    def servo(self,pos,rotation=None):
        # Bumpless: seed from the last joint COMMAND. Seeding from the measured
        # (lagging) joints let the first servo command after a move() jump
        # back by the tracking error (~5 N inertial wrist spike, no contact).
        q,ok=self.solve(pos,rotation,seed=self.data.ctrl[self.aidx].copy(),max_iter=20,tolerance=.00002)
        if ok:self.command(q)
        return ok
