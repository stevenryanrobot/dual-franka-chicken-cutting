"""Shared DP conventions: observation / action layout and pose helpers.

Observation (no simulator privileged state; the robot's own proprioception,
its bias-compensated wrist forces, the previous command, and for DP-image the
perception camera `top`):
  q_left(7) q_right(7) | tcp_left xyz,yaw (4) tcp_right xyz,yaw (4)
  | f_left(3) f_right(3) | prev_cmd_left xyz,yaw (4) prev_cmd_right xyz,yaw (4)
  = 36 dims ("prev_cmd" = the commanded TCP target now in force = last action;
  the end flag of the previous action is deliberately not fed back).
Action: cmd_left xyz,yaw (4) cmd_right xyz,yaw (4) end_flag (1) = 9 dims.
Yaw: knife = yaw of the commanded TCP frame; pad = same minus pi (the pad
frame is rot_z(yaw)@PAD_R with PAD_R = rot_z(pi)), so both are ~0 at home.
"""
import numpy as np
import mujoco as mj

OBS_KEYS=('q_left','q_right','tcp_left','tcp_right','f_left','f_right','prev_cmd_left','prev_cmd_right')
OBS_DIM=36
ACT_DIM=9
IMG_SIZE=128          # stored top-camera resolution (RGB uint8 + depth float16 in m)
FPS=10                # policy / recording rate (Hz)
# Fields that must never appear in an observation (privileged simulator state).
PRIVILEGED=('nodes','node','damage','tissue','broken','oracle','components','separated','local_rest','energy')

def wrap(a):return (np.asarray(a)+np.pi)%(2*np.pi)-np.pi

def yaw_of(M,arm_prefix):
    y=float(np.arctan2(M[1,0],M[0,0]))
    return float(wrap(y-np.pi)) if arm_prefix=='left_' else y

class PoseProbe:
    """Forward kinematics on a private MjData (never touches the executed
    robot): actual TCP pose and the TCP pose of the current joint COMMAND
    (data.ctrl), i.e. the reference the position servo is tracking - the same
    computation as SkillExecutor.commanded_pose / commanded_yaw."""
    def __init__(self,sim):
        self.sim=sim;self.d=mj.MjData(sim.model)
    def actual(self,arm):
        p,R=arm.pose();return np.r_[p,yaw_of(R,arm.prefix)]
    def commanded(self,arm):
        d=self.d;d.qpos[:]=self.sim.data.qpos;d.qpos[arm.qidx]=self.sim.data.ctrl[arm.aidx]
        mj.mj_kinematics(self.sim.model,d)
        M=d.site_xmat[arm.site].reshape(3,3)
        return np.r_[d.site_xpos[arm.site].copy(),yaw_of(M,arm.prefix)]

def proprio(sim,probe):
    """Low-dimensional observation pieces at the current instant (dict)."""
    L,R=sim.left,sim.right
    return {'q_left':sim.data.qpos[L.qidx].copy(),'q_right':sim.data.qpos[R.qidx].copy(),
            'tcp_left':probe.actual(L),'tcp_right':probe.actual(R),
            'f_left':sim.contact_force(L,False),'f_right':sim.contact_force(R,False),
            'cmd_left':probe.commanded(L),'cmd_right':probe.commanded(R)}

def obs_vector(fr,prev_cmd_left,prev_cmd_right):
    v=np.r_[fr['q_left'],fr['q_right'],fr['tcp_left'],fr['tcp_right'],fr['f_left'],fr['f_right'],prev_cmd_left,prev_cmd_right]
    assert v.shape==(OBS_DIM,);return v.astype(np.float32)

def camera_image(sim,size=IMG_SIZE):
    """top camera RGB (uint8) + depth (m, float16), area-downsampled to size x size."""
    import cv2
    rgb=sim.render('top');depth=sim.render('top',True)
    rgb=cv2.resize(rgb,(size,size),interpolation=cv2.INTER_AREA)
    depth=cv2.resize(depth.astype(np.float32),(size,size),interpolation=cv2.INTER_AREA)
    return rgb.astype(np.uint8),depth.astype(np.float16)
