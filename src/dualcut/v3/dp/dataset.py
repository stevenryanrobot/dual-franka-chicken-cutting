"""Demo dataset for the DP baselines (shared by DP-state and DP-image).

Sample at frame i (10 Hz):
  obs   = frames i-1, i (obs horizon 2; frame 0 repeated at the start)
          low-dim vector (common.OBS_DIM) with prev_cmd = cmd[i] (the command
          in force at frame i = the previous action), images for DP-image
  action= cmd_left[i+1..i+16], cmd_right[i+1..i+16], end[i+1..i+16]
          (pred horizon 16; the last frame is repeated past the end, end=1)
Normalisation: per-dimension min-max over the TRAINING demos to [-1,1]
(Normalizer, exactly invertible); images: RGB/255 and depth clipped to
[DEPTH_LO, DEPTH_HI] m, both mapped to [-1,1].
"""
import json
from pathlib import Path
import numpy as np
from .common import OBS_DIM,ACT_DIM

OBS_H=2;PRED_H=16;ACT_H=8
DEPTH_LO,DEPTH_HI=.2,1.0

class Normalizer:
    def __init__(self,lo,hi):
        self.lo=np.asarray(lo,np.float64);self.hi=np.asarray(hi,np.float64)
        span=self.hi-self.lo;self.span=np.where(span<1e-6,1.,span)   # constant dims map to -1
    @classmethod
    def fit(cls,x):x=np.asarray(x).reshape(-1,np.asarray(x).shape[-1]);return cls(x.min(0),x.max(0))
    def norm(self,x):return (2*(np.asarray(x)-self.lo)/self.span-1).astype(np.float32)
    def unnorm(self,y):return (np.asarray(y,np.float64)+1)/2*self.span+self.lo
    def dump(self):return {'lo':self.lo.tolist(),'hi':self.hi.tolist()}
    @classmethod
    def load(cls,d):return cls(d['lo'],d['hi'])

def demo_arrays(npz):
    d=np.load(npz);T=len(d['t'])
    cmd=np.c_[d['cmd_left'],d['cmd_right']]
    low=np.c_[d['q_left'],d['q_right'],d['tcp_left'],d['tcp_right'],d['f_left'],d['f_right'],cmd].astype(np.float32)
    assert low.shape[1]==OBS_DIM
    act=np.c_[cmd,d['end'][:,None]].astype(np.float32)
    assert act.shape[1]==ACT_DIM
    return {'low':low,'act':act,'rgb':d['rgb'],'depth':d['depth'],'T':T,'skill':d['skill']}

def image_tensor(rgb,depth):
    """(…,H,W,3) uint8 + (…,H,W) depth m -> (…,4,H,W) float32 in [-1,1]."""
    r=rgb.astype(np.float32)/127.5-1
    z=(np.clip(depth.astype(np.float32),DEPTH_LO,DEPTH_HI)-DEPTH_LO)/(DEPTH_HI-DEPTH_LO)*2-1
    x=np.concatenate([r,z[...,None]],-1)
    return np.moveaxis(x,-1,-3)

def build_indices(demos):
    """All (demo, frame) sample indices plus gathered obs/action index arrays."""
    oi=[];ai=[];off=0;rows=[]
    for k,d in enumerate(demos):
        T=d['T']
        for i in range(T):
            oi.append([off+max(0,i-j) for j in range(OBS_H-1,-1,-1)])
            ai.append([off+min(T-1,i+1+j) for j in range(PRED_H)])
            rows.append((k,i))
        off+=T
    return np.array(oi),np.array(ai),rows

class DemoSet:
    """Concatenated demos with gather indices (held in memory)."""
    def __init__(self,npz_files,obs_norm=None,act_norm=None,images=False):
        self.files=[str(f) for f in npz_files];demos=[demo_arrays(f) for f in self.files]
        low=np.concatenate([d['low'] for d in demos]);act=np.concatenate([d['act'] for d in demos])
        self.obs_norm=obs_norm or Normalizer.fit(low);self.act_norm=act_norm or Normalizer.fit(act)
        self.low=self.obs_norm.norm(low);self.act=self.act_norm.norm(act)
        self.oi,self.ai,self.rows=build_indices(demos);self.n=len(self.oi)
        self.frames_per_demo=[d['T'] for d in demos]
        self.images=image_tensor(np.concatenate([d['rgb'] for d in demos]),np.concatenate([d['depth'] for d in demos])) if images else None

def manifest(files):
    import hashlib
    out=[]
    for f in files:
        h=hashlib.sha256(Path(f).read_bytes()).hexdigest();j=Path(f).with_suffix('.json')
        meta=json.loads(j.read_text()) if j.exists() else {}
        out.append({'file':Path(f).name,'sha256':h,'seed':meta.get('seed'),'frames':meta.get('n_frames'),
                    'sim_seconds':meta.get('sim_seconds'),'wall_seconds':meta.get('wall_seconds')})
    return out
