"""CNN-based Diffusion Policy (Chi et al., RSS 2023), re-implemented compactly.

ConditionalUnet1D: 1D temporal U-Net over the action chunk, FiLM conditioning
on [diffusion-step embedding, flattened obs features of the obs horizon].
Noise schedule: DDPM, 100 steps, squaredcos_cap_v2, epsilon prediction,
sample clipping to [-1,1]; inference with DDIM (eta=0).
Image encoder (DP-image): torchvision ResNet18, BatchNorm replaced by
GroupNorm (16 channels/group), 4 input channels (RGB + depth), global average
pooling -> 512-d per frame, trained FROM SCRATCH (no ImageNet weights: the
4-channel stem and GroupNorm make pretrained BN statistics inapplicable).
"""
import math
import torch
import torch.nn as nn
import torch.nn.functional as F

class SinusoidalPosEmb(nn.Module):
    def __init__(self,dim):super().__init__();self.dim=dim
    def forward(self,x):
        half=self.dim//2;e=math.log(10000)/(half-1)
        e=torch.exp(torch.arange(half,device=x.device)*-e);e=x.float()[:,None]*e[None]
        return torch.cat([e.sin(),e.cos()],-1)

class Conv1dBlock(nn.Module):
    def __init__(self,i,o,k,g=8):
        super().__init__();self.b=nn.Sequential(nn.Conv1d(i,o,k,padding=k//2),nn.GroupNorm(g,o),nn.Mish())
    def forward(self,x):return self.b(x)

class CondResBlock(nn.Module):
    def __init__(self,i,o,cond_dim,k=5,g=8):
        super().__init__()
        self.blocks=nn.ModuleList([Conv1dBlock(i,o,k,g),Conv1dBlock(o,o,k,g)])
        self.cond=nn.Sequential(nn.Mish(),nn.Linear(cond_dim,2*o))   # FiLM scale+bias
        self.res=nn.Conv1d(i,o,1) if i!=o else nn.Identity();self.o=o
    def forward(self,x,c):
        h=self.blocks[0](x);sb=self.cond(c).unsqueeze(-1)
        h=sb[:,:self.o]*h+sb[:,self.o:]
        return self.blocks[1](h)+self.res(x)

class ConditionalUnet1D(nn.Module):
    def __init__(self,act_dim,global_cond_dim,step_dim=128,down_dims=(256,512,1024),k=5,g=8):
        super().__init__()
        self.step=nn.Sequential(SinusoidalPosEmb(step_dim),nn.Linear(step_dim,4*step_dim),nn.Mish(),nn.Linear(4*step_dim,step_dim))
        cd=step_dim+global_cond_dim;dims=[act_dim,*down_dims];io=list(zip(dims[:-1],dims[1:]))
        self.down=nn.ModuleList();self.up=nn.ModuleList()
        for n,(i,o) in enumerate(io):
            last=n==len(io)-1
            self.down.append(nn.ModuleList([CondResBlock(i,o,cd,k,g),CondResBlock(o,o,cd,k,g),
                                            nn.Conv1d(o,o,3,2,1) if not last else nn.Identity()]))
        m=down_dims[-1];self.mid=nn.ModuleList([CondResBlock(m,m,cd,k,g),CondResBlock(m,m,cd,k,g)])
        for i,o in reversed(io[1:]):   # as in Chi et al.: every up level upsamples (T/4 -> T)
            self.up.append(nn.ModuleList([CondResBlock(2*o,i,cd,k,g),CondResBlock(i,i,cd,k,g),nn.ConvTranspose1d(i,i,4,2,1)]))
        self.final=nn.Sequential(Conv1dBlock(down_dims[0],down_dims[0],k,g),nn.Conv1d(down_dims[0],act_dim,1))
    def forward(self,x,t,cond):
        # x: (B,T,act_dim) -> (B,act_dim,T)
        x=x.transpose(1,2);c=torch.cat([self.step(t),cond],-1);hs=[]
        for r1,r2,ds in self.down:x=r2(r1(x,c),c);hs.append(x);x=ds(x)
        for r in self.mid:x=r(x,c)
        for r1,r2,us in self.up:x=torch.cat([x,hs.pop()],1);x=r2(r1(x,c),c);x=us(x)
        return self.final(x).transpose(1,2)

def resnet18_gn(in_ch=4):
    import torchvision
    net=torchvision.models.resnet18(weights=None,norm_layer=lambda c:nn.GroupNorm(c//16,c))
    net.conv1=nn.Conv2d(in_ch,64,7,2,3,bias=False);net.fc=nn.Identity()
    return net

class DPPolicy(nn.Module):
    """Obs encoder + noise-prediction U-Net. use_image toggles DP-image."""
    def __init__(self,obs_dim,act_dim,obs_h=2,pred_h=16,use_image=False,crop=116,down_dims=(256,512,1024),img_h=None,legacy_cond=False):
        super().__init__();self.obs_dim=obs_dim;self.act_dim=act_dim;self.obs_h=obs_h;self.pred_h=pred_h
        self.use_image=use_image;self.crop=crop;self.img_h=img_h or obs_h
        self.legacy_cond=legacy_cond     # preview checkpoints: per-frame [low,img] interleaved
        cond_dim=obs_dim*obs_h+(512*self.img_h if use_image else 0)
        self.encoder=resnet18_gn(4) if use_image else None
        self.unet=ConditionalUnet1D(act_dim,cond_dim,down_dims=down_dims)
        self.sched=DDPM()
    def crop_images(self,img,train):
        # img (B,H,4,S,S): random crop in training, centre crop at inference
        S=img.shape[-1];c=self.crop
        if train:
            B=img.shape[0];i=torch.randint(0,S-c+1,(B,),device=img.device);j=torch.randint(0,S-c+1,(B,),device=img.device)
            ar=torch.arange(c,device=img.device)
            rows=(i[:,None]+ar)[:,None,None,:,None].expand(B,img.shape[1],img.shape[2],c,S)
            img=torch.gather(img,3,rows)
            cols=(j[:,None]+ar)[:,None,None,None,:].expand(B,img.shape[1],img.shape[2],c,c)
            return torch.gather(img,4,cols)
        o=(S-c)//2;return img[...,o:o+c,o:o+c]
    def cond(self,low,img=None,train=False):
        # low (B,H,obs_dim) normalised; img (B,Hi,4,S,S) in [-1,1] (Hi = last img_h frames)
        B=low.shape[0]
        if self.legacy_cond and self.use_image:
            H=img.shape[1];x=self.crop_images(img,train).reshape(B*H,*img.shape[2:3],self.crop,self.crop)
            return torch.cat([low,self.encoder(x).reshape(B,H,-1)],-1).reshape(B,-1)
        f=[low.reshape(B,-1)]
        if self.use_image:
            Hi=img.shape[1];x=self.crop_images(img,train).reshape(B*Hi,*img.shape[2:3],self.crop,self.crop)
            f.append(self.encoder(x).reshape(B,-1))
        return torch.cat(f,-1)
    def loss(self,low,act,img=None,t=None,noise=None):
        c=self.cond(low,img,train=self.training);B=act.shape[0]
        if t is None:t=torch.randint(0,self.sched.T,(B,),device=act.device)
        if noise is None:noise=torch.randn_like(act)
        x=self.sched.add_noise(act,noise,t)
        return F.mse_loss(self.unet(x,t,c),noise)
    @torch.no_grad()
    def sample(self,low,img=None,steps=10,generator=None):
        c=self.cond(low,img,train=False);B=low.shape[0]
        x=torch.randn((B,self.pred_h,self.act_dim),device=low.device,generator=generator)
        return self.sched.ddim(lambda x,t:self.unet(x,t,c),x,steps)

class DDPM:
    def __init__(self,T=100):
        self.T=T;s=.008;t=torch.linspace(0,T,T+1,dtype=torch.float64)
        f=torch.cos(((t/T)+s)/(1+s)*math.pi/2)**2;betas=torch.clamp(1-f[1:]/f[:-1],max=.999)
        self.acp=torch.cumprod(1-betas,0).float()
    def add_noise(self,x,n,t):
        a=self.acp.to(x.device)[t].view(-1,1,1);return a.sqrt()*x+(1-a).sqrt()*n
    def ddim(self,eps_fn,x,steps):
        acp=self.acp.to(x.device);ts=torch.linspace(self.T-1,0,steps,device=x.device).round().long()
        for k,t in enumerate(ts):
            a=acp[t];ap=acp[ts[k+1]] if k+1<len(ts) else torch.tensor(1.,device=x.device)
            e=eps_fn(x,t.expand(x.shape[0]))
            x0=((x-(1-a).sqrt()*e)/a.sqrt()).clamp(-1,1)
            e=(x-a.sqrt()*x0)/(1-a).sqrt()          # re-derive eps after clipping
            x=ap.sqrt()*x0+(1-ap).sqrt()*e
        return x
