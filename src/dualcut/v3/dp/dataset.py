"""Demo dataset for the DP baselines (shared by DP-state and DP-image).

Sample at frame i (10 Hz), horizons from the variant config (defaults = preview):
  low-dim obs = frames i-obs_h+1 .. i (frame 0 repeated at the start); the
                36-d vector of common.obs_vector with prev_cmd = cmd[i] (the
                command in force at frame i = the previous action). A variant
                may use only a subset of the 36 dims (`low_index`, e.g. without
                prev_cmd); never anything privileged.
  images      = the last img_h of those frames (DP-image)
  action      = cmd_left/cmd_right/end at frames i+1 .. i+pred_h
                (the last frame is repeated past the end, end=1)
Normalisation: per-dimension min-max over the TRAINING demos to [-1,1]
(Normalizer, exactly invertible); images: RGB/255 and depth clipped to
[DEPTH_LO, DEPTH_HI] m, both mapped to [-1,1].

Images of the full demo set (~85k frames) are kept as uint8 RGB + float16
depth in a memory-mapped cache file (shared page cache between processes,
built once under a file lock), gathered per batch on the CPU.
"""
import fcntl,hashlib,json,os
from pathlib import Path
import numpy as np
from .common import OBS_DIM,ACT_DIM,IMG_SIZE

OBS_H=2;PRED_H=16;ACT_H=8          # preview defaults (V0)
DEPTH_LO,DEPTH_HI=.2,1.0
PREV_CMD_SLICE=slice(28,36)        # prev_cmd_left/right in the 36-d obs vector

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

def demo_arrays(npz,images=True):
    d=np.load(npz);T=len(d['t'])
    cmd=np.c_[d['cmd_left'],d['cmd_right']]
    low=np.c_[d['q_left'],d['q_right'],d['tcp_left'],d['tcp_right'],d['f_left'],d['f_right'],cmd].astype(np.float32)
    assert low.shape[1]==OBS_DIM
    act=np.c_[cmd,d['end'][:,None]].astype(np.float32)
    assert act.shape[1]==ACT_DIM
    out={'low':low,'act':act,'T':T,'skill':d['skill']}
    if images:out.update(rgb=d['rgb'],depth=d['depth'])
    return out

def image_tensor(rgb,depth):
    """(…,H,W,3) uint8 + (…,H,W) depth m -> (…,4,H,W) float32 in [-1,1]."""
    r=rgb.astype(np.float32)/127.5-1
    z=(np.clip(depth.astype(np.float32),DEPTH_LO,DEPTH_HI)-DEPTH_LO)/(DEPTH_HI-DEPTH_LO)*2-1
    x=np.concatenate([r,z[...,None]],-1)
    return np.moveaxis(x,-1,-3)

def build_indices(Ts,obs_h=OBS_H,pred_h=PRED_H):
    """All (demo, frame) sample indices plus gathered obs/action index arrays."""
    oi=[];ai=[];off=0;rows=[]
    for k,T in enumerate(Ts):
        for i in range(T):
            oi.append([off+max(0,i-j) for j in range(obs_h-1,-1,-1)])
            ai.append([off+min(T-1,i+1+j) for j in range(pred_h)])
            rows.append((k,i))
        off+=T
    return np.array(oi),np.array(ai),rows

def _files_key(files):
    h=hashlib.sha256()
    for f in files:st=os.stat(f);h.update(f'{Path(f).name}:{st.st_size}:{int(st.st_mtime)}\n'.encode())
    return h.hexdigest()[:16]

def image_cache(files,cache_dir):
    """Memory-mapped (N,S,S,3) uint8 RGB and (N,S,S) float16 depth of all
    frames of `files` (in order). Built once (atomic rename, file lock)."""
    cache_dir=Path(cache_dir);cache_dir.mkdir(parents=True,exist_ok=True);key=_files_key(files)
    meta=cache_dir/f'{key}.json';S=IMG_SIZE
    with open(cache_dir/'.lock','w') as lk:
        fcntl.flock(lk,fcntl.LOCK_EX)
        if not meta.exists():
            Ts=[len(np.load(f)['t']) for f in files];N=sum(Ts)
            tr=cache_dir/f'{key}.rgb.tmp';td=cache_dir/f'{key}.depth.tmp'
            R=np.lib.format.open_memmap(tr,'w+',np.uint8,(N,S,S,3));D=np.lib.format.open_memmap(td,'w+',np.float16,(N,S,S))
            o=0
            for f,T in zip(files,Ts):
                d=np.load(f);R[o:o+T]=d['rgb'];D[o:o+T]=d['depth'];o+=T
            R.flush();D.flush();del R,D
            os.replace(tr,cache_dir/f'{key}.rgb.npy');os.replace(td,cache_dir/f'{key}.depth.npy')
            meta.write_text(json.dumps({'files':[str(f) for f in files],'frames':Ts})+'\n')
    return (np.load(cache_dir/f'{key}.rgb.npy',mmap_mode='r'),np.load(cache_dir/f'{key}.depth.npy',mmap_mode='r'))

class DemoSet:
    """Concatenated demos with gather indices; low-dim arrays in memory,
    images memory-mapped (if images and cache_dir) or in memory."""
    def __init__(self,npz_files,obs_norm=None,act_norm=None,images=False,obs_h=OBS_H,pred_h=PRED_H,img_h=None,
                 low_index=None,cache_dir=None):
        self.files=[str(f) for f in npz_files];demos=[demo_arrays(f,images=images and cache_dir is None) for f in self.files]
        self.low_index=np.arange(OBS_DIM) if low_index is None else np.asarray(low_index)
        low=np.concatenate([d['low'] for d in demos])[:,self.low_index];act=np.concatenate([d['act'] for d in demos])
        self.obs_norm=obs_norm or Normalizer.fit(low);self.act_norm=act_norm or Normalizer.fit(act)
        self.low=self.obs_norm.norm(low);self.act=self.act_norm.norm(act)
        self.frames_per_demo=[d['T'] for d in demos];self.skill=np.concatenate([d['skill'] for d in demos])
        self.oi,self.ai,self.rows=build_indices(self.frames_per_demo,obs_h,pred_h);self.n=len(self.oi)
        self.img_h=img_h or obs_h;self.ii=self.oi[:,-self.img_h:]
        self.rgb=self.depth=None
        if images:
            if cache_dir is not None:self.rgb,self.depth=image_cache(self.files,cache_dir)
            else:self.rgb=np.concatenate([d['rgb'] for d in demos]);self.depth=np.concatenate([d['depth'] for d in demos])
    def gather_images(self,idx):
        """uint8 rgb (B,Hi,S,S,3), float16 depth (B,Hi,S,S) for sample indices idx."""
        fi=self.ii[idx];u,inv=np.unique(fi,return_inverse=True)
        return self.rgb[u][inv.reshape(fi.shape)],self.depth[u][inv.reshape(fi.shape)]

def manifest(files):
    out=[]
    for f in files:
        h=hashlib.sha256(Path(f).read_bytes()).hexdigest();j=Path(f).with_suffix('.json')
        meta=json.loads(j.read_text()) if j.exists() else {}
        out.append({'file':Path(f).name,'sha256':h,'seed':meta.get('seed'),'frames':meta.get('n_frames'),
                    'sim_seconds':meta.get('sim_seconds'),'wall_seconds':meta.get('wall_seconds'),'git_commit':meta.get('git_commit')})
    return out
