"""Train DP-state / DP-image on the SM demos.

Checkpoint selection rule (fixed before training, written to config.json):
  the EMA weights at the evaluation point with the LOWEST validation
  denoising loss (validation demos = seeds 30000+, fixed timesteps/noise per
  validation sample, so the loss is comparable across evaluations); ties ->
  the earlier evaluation. No rollout / test scene is looked at.
"""
import argparse,copy,csv,json,math,os,time
from pathlib import Path
import numpy as np
import torch
from .dataset import DemoSet,OBS_H,PRED_H,ACT_H,manifest
from .model import DPPolicy
from .common import OBS_DIM,ACT_DIM,IMG_SIZE

RULE=('EMA weights at the evaluation with the lowest validation denoising loss '
      '(val demos seeds 30000+, fixed t/noise per sample); ties -> earlier evaluation')

class EMA:
    def __init__(self,model,power=.75,max_decay=.9999):
        self.m=copy.deepcopy(model).eval();self.power=power;self.max=max_decay;self.n=0
        for p in self.m.parameters():p.requires_grad_(False)
    @torch.no_grad()
    def update(self,model):
        self.n+=1;d=min(self.max,max(0.,1-(1+self.n)**-self.power))
        for pe,p in zip(self.m.parameters(),model.parameters()):pe.mul_(d).add_(p.detach(),alpha=1-d)
        for be,b in zip(self.m.buffers(),model.buffers()):be.copy_(b)

def to_dev(ds,dev,images):
    g={'low':torch.tensor(ds.low,device=dev),'act':torch.tensor(ds.act,device=dev),
       'oi':torch.tensor(ds.oi,device=dev),'ai':torch.tensor(ds.ai,device=dev)}
    if images:g['img']=torch.tensor(ds.images,device=dev,dtype=torch.float16)
    return g

def batch(g,idx,images):
    low=g['low'][g['oi'][idx]];act=g['act'][g['ai'][idx]]
    img=g['img'][g['oi'][idx]].float() if images else None
    return low,act,img

@torch.no_grad()
def val_loss(model,g,images,fixed,bs=256):
    tot=0.;n=g['oi'].shape[0]
    for s in range(0,n,bs):
        idx=torch.arange(s,min(n,s+bs),device=g['low'].device);low,act,img=batch(g,idx,images)
        tot+=model.loss(low,act,img,t=fixed['t'][idx],noise=fixed['noise'][idx]).item()*len(idx)
    return tot/n

@torch.no_grad()
def val_action_mse(model,g,images,sub,gen_seed=0):
    low,act,img=batch(g,sub,images);gen=torch.Generator(device=low.device).manual_seed(gen_seed)
    pred=model.sample(low,img,generator=gen)
    return float(((pred[:,:ACT_H]-act[:,:ACT_H])**2).mean())

def main(argv=None):
    ap=argparse.ArgumentParser()
    ap.add_argument('--mode',choices=['state','image'],required=True)
    ap.add_argument('--demos',required=True);ap.add_argument('--val',required=True)
    ap.add_argument('--ckpt',required=True);ap.add_argument('--evidence',required=True)
    ap.add_argument('--iters',type=int,default=20000);ap.add_argument('--batch',type=int,default=256)
    ap.add_argument('--lr',type=float,default=1e-4);ap.add_argument('--eval_every',type=int,default=1000)
    ap.add_argument('--max_minutes',type=float,default=60.);ap.add_argument('--seed',type=int,default=0)
    a=ap.parse_args(argv);images=a.mode=='image';dev='cuda'
    torch.manual_seed(a.seed);np.random.seed(a.seed)
    ck=Path(os.path.expanduser(a.ckpt));ck.mkdir(parents=True,exist_ok=True);ev=Path(a.evidence);ev.mkdir(parents=True,exist_ok=True)
    tr_files=sorted(Path(os.path.expanduser(a.demos)).glob('seed_*.npz'));va_files=sorted(Path(os.path.expanduser(a.val)).glob('seed_*.npz'))
    tr=DemoSet(tr_files,images=images);va=DemoSet(va_files,tr.obs_norm,tr.act_norm,images=images)
    model=DPPolicy(OBS_DIM,ACT_DIM,OBS_H,PRED_H,use_image=images).to(dev);ema=EMA(model)
    nparam=sum(p.numel() for p in model.parameters())
    cfg={'mode':a.mode,'obs_horizon':OBS_H,'pred_horizon':PRED_H,'action_horizon':ACT_H,'obs_dim':OBS_DIM,'act_dim':ACT_DIM,
         'image':{'camera':'top','size':IMG_SIZE,'crop':model.crop,'channels':'RGB+depth','encoder':'ResNet18-GroupNorm, from scratch'} if images else None,
         'diffusion':{'train':'DDPM 100 steps squaredcos_cap_v2 eps-pred clip','infer':'DDIM 10 steps eta=0'},
         'unet_down_dims':[256,512,1024],'params':nparam,'iters':a.iters,'batch':a.batch,'lr':a.lr,
         'optimizer':'AdamW wd 1e-6, cosine LR, 500 warmup','ema':'power 0.75 max 0.9999','eval_every':a.eval_every,
         'checkpoint_rule':RULE,'train_demos':manifest(tr_files),'val_demos':manifest(va_files),
         'train_samples':tr.n,'val_samples':va.n,'obs_norm':tr.obs_norm.dump(),'act_norm':tr.act_norm.dump(),'seed':a.seed,
         'torch':torch.__version__,'gpu':torch.cuda.get_device_name(0)}
    (ev/'config.json').write_text(json.dumps(cfg,indent=1)+'\n')
    gt=to_dev(tr,dev,images);gv=to_dev(va,dev,images)
    gen=torch.Generator(device=dev).manual_seed(1234)
    fixed={'t':torch.randint(0,model.sched.T,(va.n,),device=dev,generator=gen),
           'noise':torch.randn((va.n,PRED_H,ACT_DIM),device=dev,generator=gen)}
    sub=torch.randperm(va.n,device=dev,generator=gen)[:256]
    opt=torch.optim.AdamW(model.parameters(),lr=a.lr,weight_decay=1e-6,betas=(.95,.999))
    sched=torch.optim.lr_scheduler.LambdaLR(opt,lambda s:min(1.,(s+1)/500)*.5*(1+math.cos(math.pi*min(1.,s/a.iters))))
    log=[];best=(math.inf,None);t0=time.time();run=[]
    meta={k:cfg[k] for k in ('mode','obs_horizon','pred_horizon','action_horizon','obs_dim','act_dim','obs_norm','act_norm','image')}|{'down_dims':[256,512,1024]}
    for it in range(1,a.iters+1):
        model.train();idx=torch.randint(0,tr.n,(a.batch,),device=dev);low,act,img=batch(gt,idx,images)
        loss=model.loss(low,act,img);opt.zero_grad(set_to_none=True);loss.backward();opt.step();sched.step();ema.update(model)
        run.append(loss.item())
        stop=(time.time()-t0)/60>a.max_minutes
        if it%a.eval_every==0 or it==a.iters or stop:
            vl=val_loss(ema.m,gv,images,fixed);vam=val_action_mse(ema.m,gv,images,sub)
            row={'iter':it,'minutes':(time.time()-t0)/60,'train_loss':float(np.mean(run)),'val_denoise_loss':vl,'val_action_mse_norm':vam,'lr':sched.get_last_lr()[0]}
            run=[];log.append(row);print(json.dumps(row),flush=True)
            if vl<best[0]:
                best=(vl,it);torch.save({'model':ema.m.state_dict(),'meta':meta,'iter':it,'val_denoise_loss':vl},ck/'best.pt')
            with (ev/'train_log.csv').open('w',newline='') as f:
                w=csv.DictWriter(f,fieldnames=list(log[0]));w.writeheader();w.writerows(log)
        if stop:print('time budget reached',flush=True);break
    torch.save({'model':ema.m.state_dict(),'meta':meta,'iter':it},ck/'last.pt')
    summary={'best_iter':best[1],'best_val_denoise_loss':best[0],'iters_run':it,'minutes':(time.time()-t0)/60,'checkpoint_rule':RULE,
             'best_ckpt':str(ck/'best.pt')}
    (ev/'summary.json').write_text(json.dumps(summary,indent=1)+'\n');plot(log,ev/'train_curve.png',a.mode,best[1])
    return summary

def plot(log,path,mode,best_it):
    import matplotlib;matplotlib.use('Agg');import matplotlib.pyplot as plt
    it=[r['iter'] for r in log];fig,ax=plt.subplots(1,2,figsize=(10,3.6))
    ax[0].semilogy(it,[r['train_loss'] for r in log],label='train (running mean)')
    ax[0].semilogy(it,[r['val_denoise_loss'] for r in log],label='val (EMA, fixed t/noise)')
    if best_it:ax[0].axvline(best_it,color='k',ls='--',lw=.8,label=f'selected iter {best_it}')
    ax[0].set_xlabel('iteration');ax[0].set_ylabel('denoising MSE');ax[0].legend();ax[0].set_title(f'DP-{mode}: diffusion loss')
    ax[1].semilogy(it,[r['val_action_mse_norm'] for r in log]);ax[1].set_xlabel('iteration');ax[1].set_ylabel('MSE (normalised)')
    ax[1].set_title('val: DDIM action MSE, first 8 steps')
    fig.tight_layout();fig.savefig(path,dpi=120);plt.close(fig)

if __name__=='__main__':main()
