"""Procedural chicken-breast (fillet) geometry: hi-res surface + coarse tet mesh.

The UTA/USDA synthetic fillet dataset could not be downloaded automatically
(server answered HTTP 403 to scripted requests), so the shape is generated
procedurally: a teardrop outline, thick rounded end, thin pointed end, domed
top, flat bottom. All dimensions are SYNTHETIC (typical fillet size), not a
scan. Local frame: long axis = +y (thick end at -y), width = x, up = z,
bottom at z=0, plan centroid at the origin.
"""
from pathlib import Path
import numpy as np

DEFAULT = dict(length=0.165, width=0.080, thick=0.030, thin=0.010, edge=0.0025,
               shape_seed=7)

def _outline(phi, length, width):
    """Teardrop outline, radius in the plan for polar angle phi (about origin).
    Built from a half-width profile w(s), s in [-1,1] along y."""
    s=np.linspace(-1,1,801)
    w=(1-s)**0.85*(1+s)**0.5; w*=width/2/w.max()
    ys=s*length/2
    # signed area centroid of the outline -> recentre so origin is plan centroid
    yc=np.sum(ys*w)/np.sum(w)
    xs=np.r_[w,-w[::-1]]; yy=np.r_[ys,ys[::-1]]-yc
    ang=np.arctan2(yy,xs); rad=np.hypot(xs,yy)
    o=np.argsort(ang); ang,rad=ang[o],rad[o]
    return np.interp(np.mod(phi+np.pi,2*np.pi)-np.pi,ang,rad,period=2*np.pi)

def _thickness(x,y,p):
    """Peak thickness at plan point: thick end (-y) to thin tip (+y), plus
    smooth organic bumps (deterministic)."""
    u=np.clip((y/p['length'])+0.5,0,1)             # 0 thick end, 1 thin tip
    t=p['thin']+(p['thick']-p['thin'])*np.clip(1-u,0,1)**0.8*np.clip(0.55+1.6*u,0,1)
    rng=np.random.default_rng(p['shape_seed']); bump=0.
    for _ in range(5):
        kx,ky=rng.uniform(20,60,2);ph=rng.uniform(0,2*np.pi,2)
        bump+=np.sin(kx*x+ph[0])*np.sin(ky*y+ph[1])
    return t*(1+0.05*bump/5)

def surface(n_phi=96,n_r=20,**kw):
    """Watertight surface (verts, faces, uv, top_mask). Top dome + flat bottom
    sharing the rim ring at r=1."""
    p=dict(DEFAULT,**kw)
    phi=np.linspace(-np.pi,np.pi,n_phi,endpoint=False)
    R=_outline(phi,p['length'],p['width'])
    rs=np.linspace(0,1,n_r+1)[1:]                    # rings, r=1 last (rim)
    verts=[];uv=[];top=[]
    def add(sheet):
        idx=np.zeros((n_r,n_phi),dtype=int)
        for i,r in enumerate(rs):
            if sheet==1 and i==n_r-1: idx[i]=rim; continue
            for j in range(n_phi):
                x=r*R[j]*np.cos(phi[j]); y=r*R[j]*np.sin(phi[j])
                if sheet==0:
                    T=_thickness(x,y,p); z=p['edge']+(T-p['edge'])*(1-r**2.4)**0.55
                else:
                    z=p['edge']*max(0.,(r-0.82)/0.18)**2
                idx[i,j]=len(verts); verts.append((x,y,z))
                uv.append((x/p['width']+0.5,y/p['length']+0.5)); top.append(sheet==0)
        c=len(verts); x0=0.;y0=0.
        verts.append((0,0,(_thickness(0.,0.,p) if sheet==0 else 0.))); uv.append((.5,.5)); top.append(sheet==0)
        return idx,c
    rim=None
    tidx,tc=add(0); rim=tidx[-1]; bidx,bc=add(1)
    faces=[]
    for idx,c,flip in ((tidx,tc,False),(bidx,bc,True)):
        for j in range(n_phi):
            k=(j+1)%n_phi
            f=[(c,idx[0,j],idx[0,k])]
            for i in range(n_r-1):
                a,b,cc,d=idx[i,j],idx[i,k],idx[i+1,k],idx[i+1,j]
                f+= [(a,d,cc),(a,cc,b)]
            faces+=[(t[0],t[2],t[1]) if flip else t for t in f]
    V=np.array(verts);F=np.array(faces,dtype=np.int32)
    # orient outward (positive signed volume)
    vol=np.einsum('ij,ij->i',V[F[:,0]],np.cross(V[F[:,1]],V[F[:,2]])).sum()/6
    if vol<0:F=F[:,::-1].copy()
    return V,F,np.array(uv),np.array(top)

def inside(P,**kw):
    """Point-in-fillet test (plan outline + top/bottom height fields)."""
    p=dict(DEFAULT,**kw); P=np.atleast_2d(P)
    phi=np.arctan2(P[:,1],P[:,0]); R=_outline(phi,p['length'],p['width'])
    r=np.hypot(P[:,0],P[:,1])/R
    T=_thickness(P[:,0],P[:,1],p)
    top=p['edge']+(T-p['edge'])*np.clip(1-np.clip(r,0,1)**2.4,0,1)**0.55
    bot=p['edge']*np.clip((r-0.82)/0.18,0,None)**2
    return (r<1)&(P[:,2]>bot)&(P[:,2]<top)

def tet_mesh(target_nodes=320,spacing=None,**kw):
    """Coarse tet mesh: farthest-point-sampled surface nodes + jittered
    interior lattice, Delaunay, keep tets whose centroid is inside."""
    from scipy.spatial import Delaunay
    p=dict(DEFAULT,**kw); rng=np.random.default_rng(p['shape_seed'])
    V,F,_,_=surface(**kw)
    h=spacing or 0.0085
    # surface: farthest point sampling with min spacing h
    chosen=[int(np.argmin(V[:,2]))]; d=np.linalg.norm(V-V[chosen[0]],axis=1)
    while d.max()>h:
        k=int(np.argmax(d)); chosen.append(k); d=np.minimum(d,np.linalg.norm(V-V[k],axis=1))
    S=V[chosen]
    g=np.mgrid[-p['width']/2:p['width']/2:h, -p['length']/2-.01:p['length']/2+.01:h, h*.5:0.04:h*.8].reshape(3,-1).T
    g=g+rng.uniform(-.15,.15,g.shape)*h
    keep=inside(g,**kw)
    # interior points must keep a margin from the surface
    from scipy.spatial import cKDTree
    keep&=cKDTree(V).query(g)[0]>0.45*h
    X=np.r_[S,g[keep]]
    T=Delaunay(X).simplices
    c=X[T].mean(1); T=T[inside(c,**kw)]
    vol=tet_volumes(X,T); T[vol<0]=T[vol<0][:,[0,2,1,3]]; vol=np.abs(vol)
    T=T[vol>1e-9]
    used=np.unique(T); remap=-np.ones(len(X),int); remap[used]=np.arange(len(used))
    return X[used],remap[T]

def tet_volumes(X,T):
    a,b,c,d=(X[T[:,i]] for i in range(4))
    return np.einsum('ij,ij->i',b-a,np.cross(c-a,d-a))/6

def embed(points,X,T):
    """Barycentric embedding of points in tets (nearest tet by barycentric
    violation if outside). Returns (tet index, 4 weights)."""
    a=X[T[:,0]];M=np.stack([X[T[:,1]]-a,X[T[:,2]]-a,X[T[:,3]]-a],-1)
    Minv=np.linalg.inv(M)
    tid=np.zeros(len(points),int);W=np.zeros((len(points),4))
    for k,q in enumerate(points):
        l=np.einsum('tij,tj->ti',Minv,q-a); w=np.c_[1-l.sum(1),l]
        viol=np.maximum(-w,0).sum(1); t=int(np.argmin(viol))
        tid[k]=t;W[k]=w[t]
    return tid,W

def build(path,target_nodes=320,**kw):
    X,T=tet_mesh(target_nodes,**kw)
    vol=tet_volumes(X,T); bad=vol<0
    T[bad]=T[bad][:,[0,2,1,3]]
    V,F,UV,top=surface(**kw)
    tid,W=embed(V,X,T)
    np.savez_compressed(path,nodes=X,tets=T,surf_v=V,surf_f=F,surf_uv=UV,surf_top=top,
                        embed_tet=tid,embed_w=W,params=np.array(repr(dict(DEFAULT,**kw))))
    return path

def load(path):
    d=np.load(path,allow_pickle=False)
    return {k:d[k] for k in d.files}
