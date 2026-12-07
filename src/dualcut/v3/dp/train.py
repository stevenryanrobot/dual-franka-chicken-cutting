"""Train DP-state / DP-image on the SM demos (full phase, resumable).

  python scripts/v3_dp_train.py --model state --variant V0

Variant config: dualcut.v3.dp.variants. Selection rule (fixed before
training): evidence/v3/dp/SELECTION_RULE.md.
- every eval_every iterations: validation denoising loss of the EMA weights
  (val demos seeds 30000+, fixed t/noise per sample, generator seed 1234);
- converged = no new minimum (< (1-improve_rel) x best) in `patience`
  consecutive evaluations and >= min_iters; otherwise stop at the planned
  iteration count (end of the cosine LR schedule) or the time cap;
- EMA snapshots every snap_every iterations; candidates best / last / mid;
- resumable: last.pt (model, EMA, optimizer, scheduler, iteration, RNG
  states, log, best) written atomically (tmp + fsync + rename) at every
  evaluation (<= 1000 iterations); a rerun resumes from it, and exits at
  once if the variant has already finished.
"""
import argparse,copy,csv,json,math,os,random,time,hashlib
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import torch
from .dataset import DemoSet,manifest,DEPTH_LO,DEPTH_HI
from .model import DPPolicy
from .common import ACT_DIM,IMG_SIZE
from . import variants as V

DATA=Path(os.path.expanduser('~/Documents/chicken_cutting/data_v3/dp'))
RULE='evidence/v3/dp/SELECTION_RULE.md'

class EMA:
    def __init__(self,model,power=.75,max_decay=.9999):
        self.m=copy.deepcopy(model).eval();self.power=power;self.max=max_decay;self.n=0
        for p in self.m.parameters():p.requires_grad_(False)
    @torch.no_grad()
    def update(self,model):
        self.n+=1;d=min(self.max,max(0.,1-(1+self.n)**-self.power))
        for pe,p in zip(self.m.parameters(),model.parameters()):pe.mul_(d).add_(p.detach(),alpha=1-d)
        for be,b in zip(self.m.buffers(),model.buffers()):be.copy_(b)

def atomic_save(obj,path):
    path=Path(path);tmp=path.with_name(path.name+'.tmp')
    with open(tmp,'wb') as f:torch.save(obj,f);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def atomic_text(path,text):
    path=Path(path);tmp=path.with_name(path.name+'.tmp')
    with open(tmp,'w') as f:f.write(text);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def images_to_tensor(rgb,depth,dev):
    """uint8 (B,H,S,S,3) + float16 (B,H,S,S) numpy -> (B,H,4,S,S) float32 [-1,1] on dev."""
    r=torch.from_numpy(np.ascontiguousarray(rgb)).to(dev);d=torch.from_numpy(np.ascontiguousarray(depth)).to(dev)
    r=r.float()/127.5-1;z=(d.float().clamp(DEPTH_LO,DEPTH_HI)-DEPTH_LO)/(DEPTH_HI-DEPTH_LO)*2-1
    return torch.cat([r,z[...,None]],-1).permute(0,1,4,2,3).contiguous()

def color_jitter(img,gen=None):
    """Per-sample brightness (+-0.1 in [-1,1] units) and contrast (x0.9-1.1) on the RGB channels."""
    B=img.shape[0];dev=img.device
    b=(torch.rand(B,1,1,1,1,device=dev)*.2-.1);c=(torch.rand(B,1,1,1,1,device=dev)*.2+.9)
    rgb=img[:,:,:3];m=rgb.mean(dim=(2,3,4),keepdim=True)
    rgb=((rgb-m)*c+m+b).clamp(-1,1)
    return torch.cat([rgb,img[:,:,3:]],2)

class Batcher:
    """Low-dim tensors on the GPU; images gathered from the memmap cache on
    CPU threads (prefetch queue)."""
    def __init__(self,ds,dev,images,batch,rng,prefetch=4):
        self.ds=ds;self.dev=dev;self.images=images;self.B=batch;self.rng=rng
        self.low=torch.tensor(ds.low,device=dev);self.act=torch.tensor(ds.act,device=dev)
        self.oi=torch.tensor(ds.oi,device=dev);self.ai=torch.tensor(ds.ai,device=dev)
        self.pool=ThreadPoolExecutor(3) if images else None;self.q=deque();self.prefetch=prefetch
    def _job(self,idx):
        return idx,(self.ds.gather_images(idx) if self.images else None)
    def next(self):
        if not self.images:
            idx=self.rng.integers(0,self.ds.n,self.B);return self.get(idx,None)
        while len(self.q)<self.prefetch:self.q.append(self.pool.submit(self._job,self.rng.integers(0,self.ds.n,self.B)))
        idx,im=self.q.popleft().result();return self.get(idx,im)
    def get(self,idx,im=None):
        ti=torch.as_tensor(idx,device=self.dev)
        low=self.low[self.oi[ti]];act=self.act[self.ai[ti]]
        img=None
        if self.images:
            if im is None:im=self.ds.gather_images(idx)
            img=images_to_tensor(im[0],im[1],self.dev)
        return low,act,img

@torch.no_grad()
def val_loss(model,bv,fixed,bs=256):
    tot=0.;n=bv.ds.n
    for s in range(0,n,bs):
        idx=np.arange(s,min(n,s+bs));low,act,img=bv.get(idx)
        ti=torch.as_tensor(idx,device=low.device)
        tot+=model.loss(low,act,img,t=fixed['t'][ti],noise=fixed['noise'][ti]).item()*len(idx)
    return tot/n

@torch.no_grad()
def val_action_mse(model,bv,sub,act_h,gen_seed=0):
    low,act,img=bv.get(sub);gen=torch.Generator(device=low.device).manual_seed(gen_seed)
    pred=model.sample(low,img,generator=gen)
    return float(((pred[:,:act_h]-act[:,:act_h])**2).mean())

def rng_state():
    return {'torch':torch.get_rng_state(),'cuda':torch.cuda.get_rng_state_all(),'numpy':np.random.get_state(),'python':random.getstate()}
def set_rng_state(s):
    torch.set_rng_state(s['torch']);torch.cuda.set_rng_state_all(s['cuda']);np.random.set_state(s['numpy']);random.setstate(s['python'])

def files(d):return sorted(Path(os.path.expanduser(d)).glob('seed_*.npz'))

def run(model_kind,variant,demos=DATA/'demos',val=DATA/'val_demos',ckroot=DATA/'full',evroot='evidence/v3/dp',max_minutes=720.,seed=0,iters=None,init=None):
    c=V.config(model_kind,variant)
    if iters:c['iters']=iters
    images=model_kind=='image';dev='cuda';torch.backends.cuda.matmul.allow_tf32=True;torch.backends.cudnn.allow_tf32=True
    name=f'DP{model_kind}_{variant}';ck=Path(ckroot)/name;ck.mkdir(parents=True,exist_ok=True);ev=Path(evroot)/name;ev.mkdir(parents=True,exist_ok=True)
    for t in ck.glob('*.tmp'):t.unlink()
    lastp=ck/'last.pt';resume=torch.load(lastp,map_location='cpu',weights_only=False) if lastp.exists() else None
    if resume is not None and resume.get('finished'):
        print(f'{name}: already finished at iter {resume["iter"]}',flush=True)
        if (ev/'summary.json').exists():return json.loads((ev/'summary.json').read_text())
        return finalize(name,ck,ev,resume['log'],tuple(resume['best']),resume['iter'],resume['stop'],resume['minutes'])
    tr_files=[str(f) for f in files(demos)];va_files=[str(f) for f in files(val)]
    if resume is not None:
        assert resume['cfg']['train_files']==[Path(f).name for f in tr_files] and resume['cfg']['val_files']==[Path(f).name for f in va_files],'demo set changed since last.pt'
    li=V.low_index(c);cache=DATA/'cache'
    kw=dict(images=images,obs_h=c['obs_h'],pred_h=c['pred_h'],img_h=c['img_h'],low_index=li,cache_dir=cache)
    from .dataset import Normalizer
    initck=torch.load(init,map_location='cpu',weights_only=False) if (init and resume is None) else None
    if initck is not None:
        # v4 fine-tuning: min-max normalisers = union of the initial checkpoint's ranges and the new training
        # set's ranges (dims whose range did not grow keep exactly the mapping the initial weights expect;
        # disturbed-scene demos may leave the old range, e.g. lateral_offset, and must not be clipped)
        tmp=DemoSet(tr_files,images=False,obs_h=c['obs_h'],pred_h=c['pred_h'],img_h=c['img_h'],low_index=li)
        def union(a,b):return Normalizer(np.minimum(a.lo,b.lo),np.maximum(a.hi,b.hi))
        on=union(Normalizer.load(initck['meta']['obs_norm']),tmp.obs_norm);an=union(Normalizer.load(initck['meta']['act_norm']),tmp.act_norm)
        del tmp;tr=DemoSet(tr_files,on,an,**kw)
    elif resume is not None and resume['cfg'].get('init'):
        tr=DemoSet(tr_files,Normalizer.load(resume['meta']['obs_norm']),Normalizer.load(resume['meta']['act_norm']),**kw)
    else:tr=DemoSet(tr_files,**kw)
    va=DemoSet(va_files,tr.obs_norm,tr.act_norm,**kw)
    torch.manual_seed(seed);np.random.seed(seed);random.seed(seed)
    model=DPPolicy(len(li),ACT_DIM,c['obs_h'],c['pred_h'],use_image=images,down_dims=tuple(c['down_dims']),img_h=c['img_h']).to(dev)
    if initck is not None:model.load_state_dict(initck['model'])
    ema=EMA(model);nparam=sum(p.numel() for p in model.parameters())
    meta={'mode':model_kind,'variant':variant,'obs_horizon':c['obs_h'],'img_horizon':c['img_h'] if images else None,'pred_horizon':c['pred_h'],
          'action_horizon':c['act_h'],'obs_dim':len(li),'low_index':li,'act_dim':ACT_DIM,'down_dims':c['down_dims'],
          'obs_norm':tr.obs_norm.dump(),'act_norm':tr.act_norm.dump(),'cond_layout':'low_then_img',
          'image':{'camera':'top','size':IMG_SIZE,'crop':model.crop,'channels':'RGB+depth','encoder':'ResNet18-GroupNorm, from scratch'} if images else None}
    cfg={**c,'name':name,'params':nparam,'checkpoint_rule':RULE,
         'diffusion':{'train':'DDPM 100 steps squaredcos_cap_v2 eps-pred clip','infer':'DDIM 10 steps eta=0'},
         'optimizer':f'AdamW lr {c["lr"]} wd 1e-6 betas (.95,.999), cosine LR over {c["iters"]} iters, {c["warmup"]} warmup',
         'ema':'power 0.75 max 0.9999','train_files':[Path(f).name for f in tr_files],'val_files':[Path(f).name for f in va_files],
         'train_demos':len(tr_files),'val_demos':len(va_files),'train_samples':tr.n,'val_samples':va.n,'train_frames':int(sum(tr.frames_per_demo)),
         'init':(str(init) if init else None),'init_iter':(initck['iter'] if initck is not None else None),
         'train_demo_dirs':sorted({str(Path(f).parent) for f in tr_files}),
         'seed':seed,'torch':torch.__version__,'gpu':torch.cuda.get_device_name(0)}
    opt=torch.optim.AdamW(model.parameters(),lr=c['lr'],weight_decay=1e-6,betas=(.95,.999))
    sched=torch.optim.lr_scheduler.LambdaLR(opt,lambda s:min(1.,(s+1)/c['warmup'])*.5*(1+math.cos(math.pi*min(1.,s/c['iters']))))
    rng=np.random.default_rng([seed,7]);log=[];best=(math.inf,None);it0=0;minutes0=0.
    if resume is not None:
        model.load_state_dict(resume['model']);ema.m.load_state_dict(resume['ema']);ema.n=resume['ema_n']
        opt.load_state_dict(resume['opt']);sched.load_state_dict(resume['sched']);set_rng_state(resume['rng'])
        rng.bit_generator.state=resume['batch_rng'];log=resume['log'];best=tuple(resume['best']);it0=resume['iter'];minutes0=resume['minutes']
        print(f'{name}: resumed from iter {it0} ({minutes0:.1f} min)',flush=True)
    else:
        atomic_text(ev/'config.json',json.dumps(cfg,indent=1)+'\n')
        atomic_text(ev/'demos_manifest.json',json.dumps({'train':manifest(tr_files),'val':manifest(va_files)},indent=1)+'\n')
    bt=Batcher(tr,dev,images,c['batch'],rng);bv=Batcher(va,dev,images,256,None)
    gen=torch.Generator(device=dev).manual_seed(1234)
    fixed={'t':torch.randint(0,model.sched.T,(va.n,),device=dev,generator=gen),
           'noise':torch.randn((va.n,c['pred_h'],ACT_DIM),device=dev,generator=gen)}
    sub=np.sort(torch.randperm(va.n,device=dev,generator=gen)[:256].cpu().numpy())
    t0=time.time();run_loss=[];stop=None;it=it0
    def minutes():return minutes0+(time.time()-t0)/60
    def since_best():
        # evaluations since the last new minimum
        if best[1] is None:return 0
        return sum(1 for r in log if r['iter']>best[1])
    while stop is None:
        it+=1;model.train();low,act,img=bt.next()
        if c['low_noise']>0:low=low+c['low_noise']*torch.randn_like(low)
        if img is not None and c['color_jitter']:img=color_jitter(img)
        loss=model.loss(low,act,img);opt.zero_grad(set_to_none=True);loss.backward();opt.step();sched.step();ema.update(model)
        run_loss.append(loss.item())
        if it%c['eval_every']==0 or it>=c['iters']:
            vl=val_loss(ema.m,bv,fixed);vam=val_action_mse(ema.m,bv,sub,c['act_h'])
            row={'iter':it,'minutes':minutes(),'train_loss':float(np.mean(run_loss)),'val_denoise_loss':vl,'val_action_mse_norm':vam,'lr':sched.get_last_lr()[0]}
            run_loss=[];log.append(row);print(json.dumps(row),flush=True)
            if vl<(1-c['improve_rel'])*best[0] or best[1] is None:
                best=(vl,it);atomic_save({'model':ema.m.state_dict(),'meta':meta,'iter':it,'val_denoise_loss':vl},ck/'best.pt')
            if it%c['snap_every']==0:atomic_save({'model':ema.m.state_dict(),'meta':meta,'iter':it,'val_denoise_loss':vl},ck/f'snap_{it:06d}.pt')
            if it>=c['min_iters'] and since_best()>=c['patience']:stop='converged'
            elif it>=c['iters']:stop='planned_iters_reached'
            elif minutes()>max_minutes:stop='time_cap'
            with (ev/'train_log.csv').open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(log[0]));w.writeheader();w.writerows(log)
            if stop:
                atomic_save({'model':ema.m.state_dict(),'meta':meta,'iter':it,'val_denoise_loss':vl},ck/'final.pt')
            atomic_save({'model':model.state_dict(),'ema':ema.m.state_dict(),'ema_n':ema.n,'opt':opt.state_dict(),'sched':sched.state_dict(),
                         'rng':rng_state(),'batch_rng':rng.bit_generator.state,'log':log,'best':list(best),'iter':it,'minutes':minutes(),
                         'cfg':cfg,'meta':meta,'finished':bool(stop),'stop':stop},lastp)
    return finalize(name,ck,ev,log,best,it,stop,minutes())

def finalize(name,ck,ev,log,best,it,stop,minutes):
    # candidates (SELECTION_RULE.md): best, last(=final), mid = snapshot closest to it/2 (tie -> earlier)
    snaps=sorted(int(p.stem.split('_')[1]) for p in ck.glob('snap_*.pt'))
    mid=min(snaps,key=lambda s:(abs(s-it/2),s)) if snaps else None
    cands=[{'name':'best','iter':best[1],'file':str(ck/'best.pt'),'val_denoise_loss':best[0]},
           {'name':'last','iter':it,'file':str(ck/'final.pt'),'val_denoise_loss':log[-1]['val_denoise_loss']}]
    if mid is not None and mid not in (best[1],it):
        cands.append({'name':'mid','iter':mid,'file':str(ck/f'snap_{mid:06d}.pt'),'val_denoise_loss':next(r['val_denoise_loss'] for r in log if r['iter']==mid)})
    seen=set();cands=[x for x in cands if not (x['iter'] in seen or seen.add(x['iter']))]
    summary={'name':name,'stop':stop,'converged':stop=='converged','iters_run':it,'minutes':minutes,'best_iter':best[1],'best_val_denoise_loss':best[0],
             'candidates':cands,'checkpoint_rule':RULE}
    atomic_text(ev/'summary.json',json.dumps(summary,indent=1)+'\n');plot(log,ev/'train_curve.png',name,best[1],cands)
    return summary

def plot(log,path,name,best_it,cands=()):
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    plt.rcParams['font.sans-serif']=['Noto Sans CJK SC','DejaVu Sans'];plt.rcParams['axes.unicode_minus']=False
    it=[r['iter'] for r in log];fig,ax=plt.subplots(1,2,figsize=(11,3.8))
    ax[0].semilogy(it,[r['train_loss'] for r in log],label='训练损失（滑动平均）')
    ax[0].semilogy(it,[r['val_denoise_loss'] for r in log],label='验证去噪损失（EMA，固定 t/噪声）')
    for cnd,ls in zip(cands,('--',':','-.')):ax[0].axvline(cnd['iter'],color='k',ls=ls,lw=.8,label=f"候选 {cnd['name']} @ {cnd['iter']}")
    ax[0].set_xlabel('迭代次数');ax[0].set_ylabel('去噪 MSE');ax[0].legend(fontsize=8);ax[0].set_title(f'{name}：扩散损失')
    ax[1].semilogy(it,[r['val_action_mse_norm'] for r in log]);ax[1].set_xlabel('迭代次数');ax[1].set_ylabel('MSE（归一化）')
    ax[1].set_title('验证：DDIM 采样动作 MSE（执行段）')
    fig.tight_layout();fig.savefig(path,dpi=120);plt.close(fig)

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--model',choices=['state','image'],required=True);ap.add_argument('--variant',required=True)
    ap.add_argument('--demos',default=str(DATA/'demos'));ap.add_argument('--val',default=str(DATA/'val_demos'))
    ap.add_argument('--ckroot',default=str(DATA/'full'));ap.add_argument('--evroot',default='evidence/v3/dp')
    ap.add_argument('--max_minutes',type=float,default=720.);ap.add_argument('--iters',type=int,default=None)
    ap.add_argument('--init',default=None,help='v4: initialise weights + normalisers from this checkpoint (fine-tuning)')
    a=ap.parse_args(argv)
    return run(a.model,a.variant,a.demos,a.val,a.ckroot,a.evroot,a.max_minutes,iters=a.iters,init=a.init)

if __name__=='__main__':print(main())
