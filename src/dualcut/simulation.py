import json
import numpy as np
import mujoco as mj
from .scene import build_scene
from .tissue import Tissue
from .fillet_tissue import FilletTissue
from .control import Arm

class SimulationError(RuntimeError):pass

class Simulation:
    def __init__(self,cfg):
        self.cfg=cfg;self.tissue=FilletTissue(cfg) if cfg.tissue_model=='fillet' else Tissue(cfg);self.meat=None;self.xml=build_scene(cfg,self.tissue)
        self.model=mj.MjModel.from_xml_string(self.xml);self.data=mj.MjData(self.model)
        self.ids=np.array([self.model.body(f'node_{i}').id for i in range(self.tissue.n)])
        self.node_dof=np.array([self.model.jnt_dofadr[self.model.joint(f'node_{i}_0').id] for i in range(self.tissue.n)])
        self.left=Arm(self.model,self.data,'left_');self.right=Arm(self.model,self.data,'right_')
        if cfg.tissue_model=='fillet' and not cfg.fillet_skin:
            from .meatrender import MeatRenderer
            self.meat=MeatRenderer(self.model,self.tissue)
        self.rng=np.random.default_rng(cfg.seed);self.renderer=None;self.knife_velocity=np.zeros(3)
        self.last_knife=np.zeros(3);self.cut_enabled=False;self.rows=[];self.force_bias={};self.torque_bias={}
        self.peak_force=0.;self.peak_hold_force=0.;self.peak_abs_z=0.;self.physics_samples=0
        self.max_lateral_error=0.;self.contact_faults=0
        self.marker_geoms=np.array([self.model.geom(f'cut_marker_{i}').id for i in range(cfg.nx)] if cfg.tissue_model=='box' else [self.model.geom('lens_occluder').id],dtype=int)
        self.marker_rgba=self.model.geom_rgba[self.marker_geoms].copy();self.occluded=False
        names=[mj.mj_id2name(self.model,mj.mjtObj.mjOBJ_BODY,int(b)) or '' for b in self.model.geom_bodyid]
        self.robot_geom=np.array([name.startswith(('left_','right_')) for name in names])
        self.surface_geom=np.array([(mj.mj_id2name(self.model,mj.mjtObj.mjOBJ_GEOM,i) or '') in ('board','floor') for i in range(self.model.ngeom)])
        self.reset()

    def reset(self):
        mj.mj_resetData(self.model,self.data);self.tissue.reset();self.cut_enabled=False;self.rows=[];self.force_bias={};self.torque_bias={}
        home=np.array([0.,0.,0.,-1.57079,0.,1.57079,-.7853])
        for arm in (self.left,self.right):
            self.data.qpos[arm.qidx]=home;arm.command(home)
        mj.mj_forward(self.model,self.data)
        # Initialization only. Execution thereafter uses ctrl and mj_step.
        for arm,offset,z in ((self.left,-.16,.20),(self.right,.16,.12)):
            target=np.array([self.cfg.center_x,offset,self.cfg.table_z+z])
            q,ok=arm.solve(target,max_iter=400)
            if not ok:raise SimulationError(f'{arm.prefix} initial IK failed')
            self.data.qpos[arm.qidx]=q;arm.command(q);mj.mj_forward(self.model,self.data)
        self.last_knife=self.right.pose()[0]
        self.step_many(.4)
        for arm in (self.left,self.right):
            self.force_bias[arm.prefix]=self.sensor_force_world(arm).copy()
            self.torque_bias[arm.prefix]=self.sensor_torque_world(arm).copy()
        self.last_knife=self.right.pose()[0];self.rows=[]
        self.peak_force=0.;self.peak_hold_force=0.;self.peak_abs_z=0.;self.physics_samples=0

    def nodes(self):
        p=self.data.xpos[self.ids].copy()
        v=np.stack([self.data.qvel[self.node_dof+k] for k in range(3)],axis=1)
        return p,v

    def sensor_force_world(self,arm):
        raw=self.data.sensor(arm.prefix+'force').data.copy()
        sid=self.model.site(arm.prefix+'wrist').id
        R=self.data.site_xmat[sid].reshape(3,3)
        return R@raw

    def contact_force(self,arm,noise=True):
        f=self.force_bias.get(arm.prefix,np.zeros(3))-self.sensor_force_world(arm)
        # Force sensor is child-on-parent. Known-load integration tests validate.
        if noise and self.cfg.force_noise:f=f+self.rng.normal(0,self.cfg.force_noise,3)
        return f

    def sensor_torque_world(self,arm):
        sid=self.model.site(arm.prefix+'wrist').id
        return self.data.site_xmat[sid].reshape(3,3)@self.data.sensor(arm.prefix+'torque').data.copy()

    def contact_torque(self,arm):
        return self.torque_bias.get(arm.prefix,np.zeros(3))-self.sensor_torque_world(arm)

    def step(self,extra_force=None):
        c=self.cfg;d=self.data
        d.xfrc_applied[:]=0;d.qfrc_applied[:]=0
        # Split step: positions, body velocities and qvel are evaluated at the
        # same instant before the explicit material/cutting forces are formed
        # (after a plain mj_step, xpos lags qvel by one step).
        mj.mj_step1(self.model,d)
        p,v=self.nodes();forces=self.tissue.elastic_forces(p,v)
        kp,kR=self.right.pose()
        velocity=np.zeros(6)
        mj.mj_objectVelocity(self.model,d,mj.mjtObj.mjOBJ_SITE,self.right.site,velocity,0)
        kv=velocity[3:].copy();self.last_knife=kp.copy();self.knife_velocity=kv
        cut,kf=self.tissue.cutting_forces(p,v,kp,kv,kR,c.dt,self.cut_enabled or bool(getattr(c,'knife_contact_always',0)),velocity[:3])
        d.xfrc_applied[self.ids,:3]=forces+cut
        d.xfrc_applied[self.right.body,:3]+=kf
        d.xfrc_applied[self.right.body,3:]+=np.cross(kp-d.xipos[self.right.body],kf)+self.tissue.last_knife_torque
        if extra_force is not None:
            d.xfrc_applied[self.right.body,:3]+=np.asarray(extra_force)
        self.apply_disturbances()
        # Counteract robot gravity through generalized force, not the sensor path.
        for arm in (self.left,self.right):d.qfrc_applied[arm.didx]=d.qfrc_bias[arm.didx]
        mj.mj_step2(self.model,d)
        if self.force_bias:
            force=self.contact_force(self.right,False);hold=self.contact_force(self.left,False)
            self.peak_force=max(self.peak_force,float(np.linalg.norm(force)))
            self.peak_hold_force=max(self.peak_hold_force,float(np.linalg.norm(hold)))
            self.peak_abs_z=max(self.peak_abs_z,abs(float(force[2])));self.physics_samples+=1
            if d.ncon:
                a=d.contact.geom1;b=d.contact.geom2
                forbidden=(self.robot_geom[a]&self.robot_geom[b])|(self.robot_geom[a]&self.surface_geom[b])|(self.surface_geom[a]&self.robot_geom[b])
                if np.any(forbidden&(d.contact.dist<0)):
                    self.contact_faults+=1
                    raise SimulationError('FORBIDDEN_CONTACT: physics-step collision watchdog')
        if not np.all(np.isfinite(d.qpos)) or not np.all(np.isfinite(d.qvel)):
            raise SimulationError('NONFINITE_STATE')
        if np.max(np.abs(v))>10:raise SimulationError('TISSUE_UNSTABLE')

    def window(self,start,duration):
        return start>0 and start<=self.data.time<start+duration

    def apply_disturbances(self):
        """Declared, configurable test disturbances (all disabled by default).

        occlusion: box tissue - the fiducial markers become invisible (e.g.
        smeared); fillet - an opaque sheet covers the perception camera lens.
        Rendering only, physics unchanged. push: an external lateral
        force on the whole tissue (+y), split evenly over all nodes. knife_push:
        an external downward force on the knife body (drives an overload).
        """
        c=self.cfg;d=self.data
        occluded=self.window(c.dist_occlusion_start,c.dist_occlusion_duration)
        if occluded!=self.occluded:
            rgba=self.marker_rgba.copy()
            # box: fiducial markers vanish; fillet: lens occluder appears
            if occluded:rgba[:,3]=0. if c.tissue_model=='box' else 1.
            self.model.geom_rgba[self.marker_geoms]=rgba;self.occluded=occluded
        if self.window(c.dist_push_start,c.dist_push_duration):
            if getattr(c,'dist_push_distance',0.)>0:self.hand_push()
            else:d.xfrc_applied[self.ids,1]+=c.dist_push_force/self.tissue.n
        if self.window(c.dist_knife_push_start,c.dist_knife_push_duration):
            d.xfrc_applied[self.right.body,2]-=c.dist_knife_push_force

    def hand_push(self,wn=2*np.pi*8,zeta=1.):
        """Displacement-bounded push (cfg.dist_push_distance > 0): a PD "hand" drives
        the node-mean y of the meat along a minimum-jerk profile of
        dist_push_distance over dist_push_duration (scene actuator using the
        simulator state, like any scripted disturbance); the total force is
        capped at dist_push_force and distributed in proportion to node mass
        (uniform acceleration). After the window no force is applied."""
        c=self.cfg;d=self.data;m=self.model.body_mass[self.ids];M=float(m.sum())
        y=float(m@d.xpos[self.ids,1])/M;vy=float(m@d.qvel[self.node_dof+1])/M
        if getattr(self,'_hand_t0',None)!=c.dist_push_start:self._hand_t0=c.dist_push_start;self._hand_y0=y
        T=c.dist_push_duration;s=min(1.,max(0.,(d.time-c.dist_push_start)/T));D=c.dist_push_distance
        x_des=D*(10*s**3-15*s**4+6*s**5);v_des=D/T*(30*s**2-60*s**3+30*s**4);a_des=D/T**2*(60*s-180*s**2+120*s**3)
        F=M*(a_des+2*zeta*wn*(v_des-vy)+wn*wn*(x_des-(y-self._hand_y0)))
        F=float(np.clip(F,-c.dist_push_force,c.dist_push_force));self.last_hand_push_force=F
        d.xfrc_applied[self.ids,1]+=F*m/M

    def step_many(self,seconds,extra_force=None):
        for _ in range(round(seconds/self.cfg.dt)):self.step(extra_force)

    def forbidden_contacts(self,data=None):
        d=self.data if data is None else data;bad=[]
        for contact in d.contact:
            if contact.dist>=0:continue
            ga,gb=int(contact.geom1),int(contact.geom2)
            ba=mj.mj_id2name(self.model,mj.mjtObj.mjOBJ_BODY,int(self.model.geom_bodyid[ga])) or ''
            bb=mj.mj_id2name(self.model,mj.mjtObj.mjOBJ_BODY,int(self.model.geom_bodyid[gb])) or ''
            na=mj.mj_id2name(self.model,mj.mjtObj.mjOBJ_GEOM,ga) or ''
            nb=mj.mj_id2name(self.model,mj.mjtObj.mjOBJ_GEOM,gb) or ''
            cross=(ba.startswith('left_') and bb.startswith('right_')) or (ba.startswith('right_') and bb.startswith('left_'))
            board_blade={na,nb}=={'board','knife_blade'}
            robot_board=((ba.startswith(('left_','right_')) and nb=='board') or (bb.startswith(('left_','right_')) and na=='board'))
            same_arm=any(ba.startswith(prefix) and bb.startswith(prefix) for prefix in ('left_','right_'))
            if cross or same_arm or board_blade or robot_board:bad.append((na or ba,nb or bb,float(contact.dist)))
        return bad

    def check_pose(self,arm,q):
        d=arm.plan_data;d.qpos[:]=self.data.qpos;d.qpos[arm.qidx]=q;mj.mj_forward(self.model,d)
        return self.forbidden_contacts(d)

    def record(self,phase):
        kp,kR=self.right.pose();lp,_=self.left.pose();p,_=self.nodes()
        if hasattr(self.tissue,'update_progress'):self.tissue.update_progress(p,kp,kR)
        row={'t':float(self.data.time),'phase':phase,'knife_x':kp[0],'knife_y':kp[1],'knife_z':kp[2],
             'pad_z':lp[2],'force_z':self.contact_force(self.right,False)[2],
             'hold_force_z':self.contact_force(self.left,False)[2],
             'force_norm':float(np.linalg.norm(self.contact_force(self.right,False))),
             'hold_force_norm':float(np.linalg.norm(self.contact_force(self.left,False))),
             'material_force_z':self.tissue.last_knife_force[2],
             'fracture_power':self.tissue.last_power,'broken_fraction':self.tissue.broken_fraction,
             'damage_mean':float(self.tissue.damage.mean()),'tissue_x':float(p[:,0].mean()),'tissue_y':float(p[:,1].mean())}
        self.rows.append(row);return row

    def render(self,camera='top',depth=False):
        if self.renderer is None:self.renderer=mj.Renderer(self.model,height=self.cfg.image_height,width=self.cfg.image_width)
        if depth:self.renderer.enable_depth_rendering()
        else:self.renderer.disable_depth_rendering()
        if self.meat is not None:self.meat.update(self.renderer,self.nodes()[0])
        self.renderer.update_scene(self.data,camera=camera)
        return self.renderer.render().copy()

    def close(self):
        if self.renderer:self.renderer.close();self.renderer=None

    def __enter__(self):return self
    def __exit__(self,*args):self.close()
