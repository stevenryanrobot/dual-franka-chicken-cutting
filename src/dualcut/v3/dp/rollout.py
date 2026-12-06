"""Closed-loop DP rollout in the same simulation / IK / servo / watchdog.

Policy at 10 Hz (obs horizon 2, predicts 16 actions, executes the first 8,
then re-plans: receding horizon). Between policy steps the TCP references are
linearly interpolated at the 100 Hz control rate and executed with
  knife: sim.right.servo(ref, rot_z(yaw))
  pad:   sim.left.servo(ref, rot_z(yaw) @ PAD_R)
(the same Arm.servo IK used by every skill), and every control tick goes
through SkillExecutor.tick() (same physics substeps, overload checks, guard()
watchdog, sim.record) of a SkillExecutor instance with holding=False (its
skills are never called). A watchdog exception = failure (reason recorded).
End: end flag (>0.5) on ACT_END_K consecutive executed policy steps, or the
120 s episode limit (then the unified evaluator decides, V3_DESIGN §7).
Servo IK: if Arm.servo does not converge the previous joint command is kept;
IK_FAIL_TICKS consecutive non-converged ticks = failure DP_IK_FAILED.
"""
import time
import numpy as np
import torch
from ...simulation import SimulationError
from ...skills import SkillExecutor,rot_z,PAD_R
from .common import PoseProbe,proprio,obs_vector,camera_image,ACT_DIM
from .dataset import Normalizer,image_tensor,ACT_H
from .model import DPPolicy

ACT_END_K=3;IK_FAIL_TICKS=10

def load_policy(path,dev='cuda'):
    ck=torch.load(path,map_location=dev,weights_only=False);m=ck['meta']
    pol=DPPolicy(m['obs_dim'],m['act_dim'],m['obs_horizon'],m['pred_horizon'],use_image=m['image'] is not None,
                   down_dims=tuple(m.get('down_dims',(256,512,1024))),img_h=m.get('img_horizon'),
                   legacy_cond='cond_layout' not in m).to(dev)
    pol.load_state_dict(ck['model']);pol.eval()
    return pol,Normalizer.load(m['obs_norm']),Normalizer.load(m['act_norm']),m,ck

class DPRunner:
    def __init__(self,sim,ckpt,dev='cuda',frame_cb=None,seed=0):
        self.sim=sim;self.dev=dev;self.pol,self.on,self.an,self.meta,_=load_policy(ckpt,dev)
        self.images=self.meta['image'] is not None;self.probe=PoseProbe(sim)
        self.low_index=np.asarray(self.meta.get('low_index',range(36)))
        self.act_h=int(self.meta.get('action_horizon',ACT_H))
        self.img_h=int(self.meta.get('img_horizon') or self.meta['obs_horizon'])
        # Executor used ONLY for its tick() (physics + watchdog) and guard();
        # holding=False: no admittance loop, no skills.
        self.ex=SkillExecutor(sim,'rgbd','force',None);self.ex.holding=False
        self.ticks_per_step=sim.cfg.control_hz//10      # 100 Hz control ticks per 10 Hz policy step
        self.frame_cb=frame_cb;self.gen=torch.Generator(device=dev).manual_seed(seed)
        self.hist_low=[];self.hist_img=[];self.latency=[];self.log=[];self.ik_fail=0;self.ik_fail_total=0
        self.warmup()

    @torch.no_grad()
    def warmup(self):
        # CUDA/cuDNN warm-up on dummy inputs before the episode (not timed, no sim access)
        H=self.meta['obs_horizon'];low=torch.zeros((1,H,self.meta['obs_dim']),device=self.dev)
        img=torch.zeros((1,self.img_h,4,128,128),device=self.dev) if self.images else None
        for _ in range(3):self.pol.sample(low,img)
        if self.dev=='cuda':torch.cuda.synchronize()

    def observe(self):
        fr=proprio(self.sim,self.probe)
        low=obs_vector(fr,fr['cmd_left'],fr['cmd_right'])      # prev action = command in force
        self.hist_low.append(self.on.norm(low[self.low_index]))
        if self.images:
            rgb,depth=camera_image(self.sim);self.hist_img.append(image_tensor(rgb,depth))
        H=self.meta['obs_horizon']
        while len(self.hist_low)<H:self.hist_low.insert(0,self.hist_low[0])
        if self.images:
            while len(self.hist_img)<H:self.hist_img.insert(0,self.hist_img[0])
        self.hist_low=self.hist_low[-H:];self.hist_img=self.hist_img[-self.img_h:]
        return fr

    def infer(self):
        t=time.perf_counter()
        low=torch.tensor(np.stack(self.hist_low)[None],device=self.dev)
        img=torch.tensor(np.stack(self.hist_img[-self.img_h:])[None],device=self.dev) if self.images else None
        a=self.pol.sample(low,img,generator=self.gen)[0].cpu().numpy()
        if self.dev=='cuda':torch.cuda.synchronize()
        self.latency.append(1000*(time.perf_counter()-t))
        return self.an.unnorm(a)

    def servo_tick(self,refL,yawL,refR,yawR):
        okR=self.sim.right.servo(refR,rot_z(yawR));okL=self.sim.left.servo(refL,rot_z(yawL)@PAD_R)
        if okR and okL:self.ik_fail=0
        else:
            self.ik_fail+=1;self.ik_fail_total+=1
            if self.ik_fail>=IK_FAIL_TICKS:raise SimulationError('DP_IK_FAILED')
        self.ex.tick('dp',update_hold=False)

    def run(self,max_time=None):
        s=self.sim;c=s.cfg;max_time=max_time or c.max_episode_time;t_start=float(s.data.time)
        n_steps=int(round(max_time*10))-1       # stop one policy step before the guard's EPISODE_TIMEOUT
        queue=[];end_run=0;ended_by=None;failure=None;steps=0
        fr=self.observe()
        if self.frame_cb:self.frame_cb(s)
        cur=np.r_[fr['cmd_left'],fr['cmd_right']]
        try:
            for k in range(n_steps):
                if not queue:queue=list(self.infer()[:self.act_h])
                a=queue.pop(0);steps+=1
                tgt=a[:8];flag=float(a[8])
                for j in range(1,self.ticks_per_step+1):
                    r=cur+(tgt-cur)*j/self.ticks_per_step
                    self.servo_tick(r[0:3],r[3],r[4:7],r[7])
                cur=tgt.copy()
                fr=self.observe()
                if self.frame_cb:self.frame_cb(s)
                self.log.append({'t':float(s.data.time),'step':k,'cmd':tgt.tolist(),'end_flag':flag,'f_right':fr['f_right'].tolist(),'f_left':fr['f_left'].tolist()})
                end_run=end_run+1 if flag>.5 else 0
                if end_run>=ACT_END_K:ended_by='end_flag';break
            else:ended_by='timeout'
        except (SimulationError,ValueError) as e:
            failure=str(e);ended_by='watchdog'
            # keep the failing sample (as SkillExecutor.execute does)
            if np.all(np.isfinite(s.data.qpos)):s.record('failure')
        lat=np.array(self.latency) if self.latency else np.array([np.nan])
        return {'ended_by':ended_by,'watchdog':failure,'policy_steps':steps,'inferences':len(self.latency),
                'latency_ms_mean':float(lat.mean()),'latency_ms_p95':float(np.percentile(lat,95)),
                'inference_hz':float(1000/lat.mean()),'ik_nonconverged_ticks':self.ik_fail_total,
                'sim_seconds':float(s.data.time)-t_start}
