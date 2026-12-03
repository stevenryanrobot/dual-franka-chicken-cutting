"""Procedural edge-grain butcher-block texture for the cutting board
(assets/textures/wood_board.png). Self-generated: no third-party license.

Colour constraint: every texel has blue < 0.40*red so the board can never
pass the markerless chicken colour mask in vision.meat_points
(b > .45 r), independent of the depth test.
"""
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]

def smooth_noise(rng,shape,cells):
    g=rng.random((cells[0]+3,cells[1]+3))
    y=np.linspace(0,cells[0],shape[0],endpoint=False);x=np.linspace(0,cells[1],shape[1],endpoint=False)
    iy=y.astype(int);ix=x.astype(int);fy=(y-iy)[:,None];fx=(x-ix)[None,:]
    fy=fy*fy*(3-2*fy);fx=fx*fx*(3-2*fx)
    a=g[iy][:,ix];b=g[iy][:,ix+1];c=g[iy+1][:,ix];d=g[iy+1][:,ix+1]
    return a*(1-fx)*(1-fy)+b*fx*(1-fy)+c*(1-fx)*fy+d*fx*fy

def make(size=1024,strips=12,seed=7):
    rng=np.random.default_rng(seed);H=W=size
    yy,xx=np.mgrid[0:H,0:W].astype(float)
    img=np.zeros((H,W,3))
    edges=np.r_[0,np.sort(rng.uniform(0,1,strips-1)),1]
    edges=np.r_[0,np.cumsum(rng.uniform(.7,1.3,strips))];edges=edges/edges[-1]*H
    warp=smooth_noise(rng,(H,W),(6,3))*30+smooth_noise(rng,(H,W),(24,10))*6
    fine=smooth_noise(rng,(H,W),(400,8))
    for k in range(strips):
        y0,y1=edges[k],edges[k+1];m=(yy>=y0)&(yy<y1)
        tone=rng.uniform(-.10,.10)
        base=np.array([.62,.43,.24])*(1+tone)+rng.uniform(-.02,.02,3)*[1,1,0]
        freq=rng.uniform(.10,.22);phase=rng.uniform(0,6.3)
        # long grain lines along x, wavering
        rings=np.sin((yy+warp*rng.uniform(.6,1.4))*freq+phase)
        rings=np.clip(rings,-1,1);lines=np.exp(-((rings-.95)/.05)**2)
        grain=.82+.10*(fine-.5)+.06*np.sin(xx*rng.uniform(.002,.006)+phase)
        col=base[None,None,:]*grain[...,None]*(1-.22*lines[...,None])
        img[m]=col[m]
        # glue line between strips
        g=(np.abs(yy-y0)<1.2);img[g]*=.80
    pores=(rng.random((H,W))<.004);img[pores]*=.78
    img=np.clip(img,0,1)
    # enforce b < .40 r (see module docstring)
    img[...,2]=np.minimum(img[...,2],.39*img[...,0])
    return (img*255).astype(np.uint8)

if __name__=='__main__':
    out=ROOT/'assets/textures/wood_board.png';out.parent.mkdir(parents=True,exist_ok=True)
    a=make();Image.fromarray(a).save(out)
    r=a[...,0].astype(float);b=a[...,2].astype(float)
    print(out,a.shape,'max b/r',float((b/np.maximum(r,1)).max()))
