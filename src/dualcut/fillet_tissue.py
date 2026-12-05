"""Chicken-breast tissue on a tetrahedral link network (path A, synthetic).

Nodes are 3-translational-DOF particles integrated by the physics engine;
this module only returns forces (applied through xfrc_applied, with equal and
opposite reactions on the knife). All parameters are SYNTHETIC, not a
calibrated chicken model.

Physics:
  * every tet edge is a damageable spring+damper link; stiffness and fracture
    energy depend on the angle to a fibre-direction field (along the long axis
    of the breast, slightly fanned);
  * per-tet volume preservation (penalty on signed volume change), disabled
    once any edge of the tet is broken;
  * cutting = the blade actually sweeps through links: a link is in the
    process zone only while its segment crosses the blade plane inside the
    blade's extent along the edge, at or slightly below the cutting edge.
    No predefined cut surface; the cut goes wherever the knife goes;
  * the process zone is a rate-independent elastoplastic (return-mapping)
    traction per link, as in the first-round fix; its magnitude ramps
    linearly over a short band b ahead of the edge so the resistance is continuous
    with depth; work done against it is fracture energy; a link breaks when
    its energy reaches Gc(theta) * A_link. Damage is monotone;
  * blade side faces push nodes out of the blade slab (one-sided penalty +
    regularized friction), so the two halves part on either side of the knife;
  * "separated" = union-find over unbroken links gives >= 2 components each
    holding >= sep_mass_fraction of the mass (oracle_graph, evaluator only).
"""
import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from .config import ROOT
from . import fillet as fgeom

def straight_profile(cfg):
    h=cfg.knife_half_length
    return dict(edge=np.array([[-h,0.],[h,0.]]),spine_z=0.05,thickness=0.002,x_min=-h,x_max=h)

def blade_profile(cfg):
    try:
        from .tools import blade_profile as bp
        prof=bp(cfg)
    except (ImportError,AttributeError):
        prof=straight_profile(cfg)
    prof=dict(prof); prof['edge']=np.asarray(prof['edge'],float)
    return prof

class FilletTissue:
    def __init__(self,cfg,mesh_path=None):
        self.cfg=cfg; c=cfg
        d=fgeom.load(mesh_path or ROOT/f'assets/fillet/{getattr(c,"fl_mesh","fillet_v1")}.npz')
        S=np.array([getattr(c,'fl_scale_x',1.),getattr(c,'fl_scale_y',1.),getattr(c,'fl_scale_z',1.)])
        if np.any(S!=1.):
            # v3 shape/size randomisation: linear map, so the barycentric
            # render-surface embedding stays exact.
            d=dict(d);d['nodes']=d['nodes']*S;d['surf_v']=d['surf_v']*S
        rng=np.random.default_rng(c.seed)
        shift=rng.uniform(-c.position_jitter,c.position_jitter,2)
        self.yaw=c.tissue_yaw+(rng.uniform(-c.yaw_jitter,c.yaw_jitter) if c.yaw_jitter>0 else 0.)
        cy,sy=np.cos(self.yaw),np.sin(self.yaw); self.R0=np.array([[cy,-sy,0],[sy,cy,0],[0,0,1]])
        self.center=np.array([c.center_x+shift[0],c.center_y+shift[1],c.table_z])
        lift=np.array([0,0,c.fl_node_radius])
        X=d['nodes']; self.local_rest=X.copy()
        self.rest=self.center+lift+X@self.R0.T; self.n=len(X)
        T=d['tets'].astype(int); self.tets=T
        vol=fgeom.tet_volumes(X,T); assert (vol>0).all(); self.tet_vol0=vol
        self.volume=float(vol.sum())
        m=np.zeros(self.n); np.add.at(m,T.ravel(),np.repeat(vol/4,4)); self.node_mass=m*c.fl_density
        E={}
        for k,t in enumerate(T):
            for i in range(4):
                for j in range(i+1,4):
                    E.setdefault(tuple(sorted((int(t[i]),int(t[j])))),[]).append(k)
        self.edges=np.array(sorted(E),dtype=int)
        eidx={e:i for i,e in enumerate(map(tuple,self.edges))}
        self.tet_edges=np.array([[eidx[tuple(sorted((int(t[i]),int(t[j]))))] for i in range(4) for j in range(i+1,4)] for t in T])
        a,b=self.edges.T
        dl=X[b]-X[a]; self.rest_lengths=np.linalg.norm(dl,axis=1)
        mid=(X[a]+X[b])/2; f=self.fiber_local_at(mid)
        self.cos_fiber=np.abs(np.sum(dl*f,axis=1))/self.rest_lengths
        c2=self.cos_fiber**2
        self.k=c.fl_k*(1+(c.fl_k_ratio-1)*c2)
        self.c=np.full(len(self.edges),c.fl_c)
        # Explicit-integration mass scaling (standard in explicit dynamics):
        # each node gets at least the mass that keeps omega*dt <= 1.4 at the
        # reference step 1 ms for its summed link + volume stiffness and
        # c*dt/m <= 1 for damping; total mass is kept equal to the
        # physical density*volume (other nodes scaled down accordingly).
        Ks=np.zeros(self.n);np.add.at(Ks,a,self.k);np.add.at(Ks,b,self.k)
        Cs=np.zeros(self.n);np.add.at(Cs,a,self.c);np.add.at(Cs,b,self.c)
        # per-tet volume modulus, capped so a sliver tet is no stiffer than
        # one link (|grad V|^2 * kappa / V0 <= k across fibre)
        x0,x1,x2,x3=(X[T[:,i]] for i in range(4))
        G=[None,np.cross(x2-x0,x3-x0)/6,np.cross(x3-x0,x1-x0)/6,np.cross(x1-x0,x2-x0)/6];G[0]=-(G[1]+G[2]+G[3])
        g2=np.max([np.sum(g*g,1) for g in G],axis=0)
        self.tet_kappa=np.minimum(c.fl_bulk,c.fl_k*vol/g2)
        for i in range(4):np.add.at(Ks,T[:,i],self.tet_kappa*np.sum(G[i]**2,1)/vol)
        Ks*=1.15  # cross-coupling allowance
        dref=1e-3;floor=np.maximum(Ks*dref**2/1.4**2,Cs*dref/1.0)
        M=self.node_mass.sum();mm=self.node_mass.copy()
        for _ in range(50):
            mm=np.maximum(mm,floor);mm*=M/mm.sum()
            if np.all(mm>=floor*(1-1e-9)):break
        if not np.all(mm>=floor*0.999):raise ValueError('fillet stiffness too high for mass scaling at 1 ms')
        self.mass_lumped=self.node_mass;self.node_mass=mm;self.mass=float(M)
        # A_link: expected cut area represented by one link (isotropic
        # crossing statistics: links per unit cut area = sum(l)/(2V)).
        self.area_link=2*self.volume/float(self.rest_lengths.sum())
        self.gc=c.fl_gc*(1+(c.fl_gc_ratio-1)*c2)
        self.critical_energy=self.gc*self.area_link
        # Hi-res render surface (world rest) + embedding, for renderers.
        self.surf_v_rest=self.center+lift+d['surf_v']@self.R0.T
        self.surf_f=d['surf_f'];self.surf_uv=d['surf_uv'];self.surf_top=d['surf_top']
        self.embed_tet=d['embed_tet'];self.embed_w=d['embed_w']
        self.fiber_local=f  # per-edge fibre (local frame)
        self.blade=blade_profile(c)
        self.reset()

    def fiber_local_at(self,P):
        c=self.cfg; P=np.atleast_2d(P)
        v=np.c_[c.fl_fiber_fan*P[:,0]/0.04,np.ones(len(P)),np.zeros(len(P))]
        return v/np.linalg.norm(v,axis=1,keepdims=True)

    def fiber_world_at_nodes(self):
        return self.fiber_local_at(self.local_rest)@self.R0.T

    fracture_enabled=True
    side_override=None

    def reset(self):
        E=len(self.edges)
        self.energy=np.zeros(E); self.damage=np.zeros(E)
        self.cross_t=np.full(E,np.nan); self.traction=np.zeros((E,2))
        self.side=np.zeros(self.n,dtype=np.int8)
        self.last_knife_force=np.zeros(3); self.last_knife_torque=np.zeros(3); self.last_power=0.0
        self.last_contact_force=np.zeros(3); self._cc_version=-1; self._cc=None
        self.fracture_work=0.0

    @property
    def broken(self):
        return self.damage>=1

    def process_zone_energy(self):
        return float(np.sum(self.traction**2)/(2*self.cfg.process_stiffness))

    # ------------------------------------------------------------------ elastic
    def elastic_forces(self,p,v):
        c=self.cfg; out=np.zeros_like(p)
        alive=self.damage<1
        e=self.edges[alive]; a,b=e.T
        delta=p[b]-p[a]; L=np.linalg.norm(delta,axis=1); u=delta/np.maximum(L[:,None],1e-12)
        rel=np.sum((v[b]-v[a])*u,axis=1)
        f=(self.k[alive]*(L-self.rest_lengths[alive])+self.c[alive]*rel)[:,None]*u
        np.add.at(out,a,f); np.add.at(out,b,-f)
        # volume preservation on intact tets
        intact=~np.any(self.damage[self.tet_edges]>=1,axis=1)
        T=self.tets[intact]; V0=self.tet_vol0[intact]
        x0,x1,x2,x3=(p[T[:,i]] for i in range(4))
        V=np.einsum('ij,ij->i',x1-x0,np.cross(x2-x0,x3-x0))/6
        s=(-self.tet_kappa[intact]*(V-V0)/V0)[:,None]
        g1=np.cross(x2-x0,x3-x0)/6; g2=np.cross(x3-x0,x1-x0)/6; g3=np.cross(x1-x0,x2-x0)/6
        g0=-(g1+g2+g3)
        for i,g in enumerate((g0,g1,g2,g3)): np.add.at(out,T[:,i],s*g)
        return out

    def elastic_energy(self,p):
        alive=self.damage<1;a,b=self.edges[alive].T
        L=np.linalg.norm(p[b]-p[a],axis=1)
        e=0.5*np.sum(self.k[alive]*(L-self.rest_lengths[alive])**2)
        intact=~np.any(self.damage[self.tet_edges]>=1,axis=1)
        T=self.tets[intact];V0=self.tet_vol0[intact];x0,x1,x2,x3=(p[T[:,i]] for i in range(4))
        V=np.einsum('ij,ij->i',x1-x0,np.cross(x2-x0,x3-x0))/6
        return float(e+0.5*np.sum(self.tet_kappa[intact]*(V-V0)**2/V0))

    # ------------------------------------------------------------------ blade
    def edge_z(self,x):
        e=self.blade['edge']; return np.interp(x,e[:,0],e[:,1])

    def cutting_forces(self,p,v,knife_pos,knife_vel,knife_rotation,dt,enabled=True,knife_omega=None):
        """World forces on nodes and the total world force on the knife
        (applied at knife_pos; extra torque in last_knife_torque)."""
        c=self.cfg; node=np.zeros_like(p); total=np.zeros(3); torque=np.zeros(3)
        self.last_power=0.0
        if not enabled:
            self.traction[:]=0.; self.side[:]=0
            self.last_knife_force=total; self.last_knife_torque=torque; self.last_contact_force=total.copy()
            return node,total
        R=knife_rotation; bl=self.blade; om=np.zeros(3) if knife_omega is None else np.asarray(knife_omega)
        loc=(p-knife_pos)@R
        # ---------------- process zone over links crossing the blade plane
        alive=self.damage<1
        a,b=self.edges.T
        ya,yb=loc[a,1],loc[b,1]
        # a node exactly on the plane counts as the + side
        cross=alive&((ya>=0)!=(yb>=0))
        t=np.where(cross,ya/np.where(cross,ya-yb,1.),0.)
        cp=loc[a]+t[:,None]*(loc[b]-loc[a])
        ze=self.edge_z(cp[:,0]); depth=ze-cp[:,2]          # >0: below the edge (ahead)
        band=c.fl_band
        active=cross&(cp[:,0]>=bl['x_min'])&(cp[:,0]<=bl['x_max'])&(depth<band)&(cp[:,2]<=bl['spine_z'])
        if not self.fracture_enabled:active[:]=False   # presentation only (see make_video_v2)
        self.traction[~active]=0.
        idx=np.flatnonzero(active)
        if len(idx):
            ti=t[idx][:,None]
            pw=p[a[idx]]+ti*(p[b[idx]]-p[a[idx]])
            vm=(1-ti)*v[a[idx]]+ti*v[b[idx]]
            vk=knife_vel+np.cross(om,pw-knife_pos)
            rv=(vk-vm)@R
            # Linear ramp over the last `band` ahead of the edge, full behind it:
            # integral of M over the ramp = Ecrit, so a link at the cutting
            # edge has just broken (no lag), and nothing acts farther ahead.
            w=np.clip(1-depth[idx]/band,0.,1.)
            M=2*self.critical_energy[idx]/band*w
            s=c.slice_factor;rs=np.sqrt(s)
            # Explicit-integration stability of the process zone (numerical,
            # not a material parameter): the stiffness a node feels from its
            # active links, sum k*w^2 (w = its crossing-point weight), must keep
            # omega*dt <= ~0.7 on the (mass-scaled) node; otherwise a knife
            # held still in the zone makes the node chatter and the return
            # mapping does plastic work (found by the Isaac port, cut_w3).
            wa=1-t[idx];wb=t[idx];S=np.zeros(len(p))
            np.add.at(S,a[idx],wa**2);np.add.at(S,b[idx],wb**2)
            m=self.node_mass;smax=max(1.,s)
            kcap=c.fl_process_stab*np.minimum(m[a[idx]]/np.maximum(S[a[idx]],1e-12),m[b[idx]]/np.maximum(S[b[idx]],1e-12))/(smax*dt*dt)
            k=np.minimum(c.process_stiffness,kcap)
            eta=np.c_[rs*rv[:,0],rv[:,2]]*dt
            trial=self.traction[idx]-k[:,None]*eta
            trial[:,1]=np.maximum(trial[:,1],0.)
            norm=np.hypot(trial[:,0],trial[:,1])
            yielding=norm>M
            scale=np.where(yielding,M/np.maximum(norm,1e-30),1.)
            new=trial*scale[:,None]
            work=np.where(yielding,M*(norm-M)/k,0.)
            work=np.minimum(work,np.maximum(0.,self.critical_energy[idx]-self.energy[idx]))
            self.traction[idx]=new
            fl=np.c_[rs*new[:,0],np.zeros(len(idx)),new[:,1]]
            f=fl@R.T
            total+=f.sum(0); torque+=np.cross(pw-knife_pos,f).sum(0)
            np.add.at(node,a[idx],-(1-ti)*f); np.add.at(node,b[idx],-ti*f)
            self.energy[idx]=np.minimum(self.critical_energy[idx],self.energy[idx]+work)
            self.damage[idx]=np.minimum(1.,self.energy[idx]/self.critical_energy[idx])
            done=idx[self.damage[idx]>1-1e-10]
            self.damage[done]=1.; self.traction[done]=0.
            self.cross_t[done]=t[done]
            self.last_power=float(work.sum()/dt); self.fracture_work+=float(work.sum())
        # ---------------- blade side faces push nodes out of the blade slab
        h=bl['thickness']/2+c.fl_contact_margin
        inx=(loc[:,0]>=bl['x_min'])&(loc[:,0]<=bl['x_max'])
        ze_n=self.edge_z(loc[:,0])
        inslab=inx&(loc[:,2]>=ze_n)&(loc[:,2]<=bl['spine_z'])&(np.abs(loc[:,1])<h)
        self.side[~inslab]=0
        new_side=inslab&(self.side==0)
        if self.side_override is None:self.side[new_side]=np.where(loc[new_side,1]>=0,1,-1)
        else:self.side[new_side]=self.side_override[new_side]   # presentation only (see make_video_v2)
        cf=np.zeros(3)
        ids=np.flatnonzero(inslab)
        if len(ids):
            sgn=self.side[ids].astype(float)
            pen=h-sgn*loc[ids,1]                                  # >0 inside
            vk=knife_vel+np.cross(om,p[ids]-knife_pos)
            rel=(v[ids]-vk)@R
            fn=np.maximum(0.,c.fl_contact_k*pen-c.fl_contact_c*sgn*rel[:,1])
            vt=rel[:,[0,2]]; vtn=np.sqrt(np.sum(vt**2,1)+1e-6)
            ft=-c.fl_blade_mu*fn[:,None]*vt/vtn[:,None]
            flc=np.c_[ft[:,0],sgn*fn,ft[:,1]]
            fw=flc@R.T
            node[ids]+=fw
            cf=-fw.sum(0); total+=cf
            torque+=np.cross(p[ids]-knife_pos,-fw).sum(0)
        self.last_contact_force=cf
        self.last_knife_force=total.copy(); self.last_knife_torque=torque
        return node,total

    # ------------------------------------------------------------- evaluation
    def components(self):
        ver=int(np.count_nonzero(self.damage>=1))
        if ver!=self._cc_version:
            alive=self.damage<1;a,b=self.edges[alive].T
            g=coo_matrix((np.ones(len(a)),(a,b)),shape=(self.n,self.n))
            n,lab=connected_components(g,directed=False)
            frac=np.bincount(lab,weights=self.node_mass,minlength=n)/self.mass
            self._cc=(n,lab,frac); self._cc_version=ver
        return self._cc

    @property
    def separated(self):
        _,_,frac=self.components()
        return bool(np.sum(frac>=self.cfg.fl_sep_mass_fraction)>=2)

    @property
    def broken_fraction(self):
        """Evaluator-only progress: broken links / (broken links + intact
        links currently straddling the blade plane, as last seen)."""
        nb=int(np.count_nonzero(self.damage>=1))
        if nb==0: return 0.
        if self.separated: return 1.
        return nb/(nb+getattr(self,'_straddle',0))

    def update_progress(self,p,knife_pos,knife_rotation):
        loc=(p-knife_pos)@knife_rotation;a,b=self.edges.T
        alive=self.damage<1;cr=alive&((loc[a,1]>=0)!=(loc[b,1]>=0))
        cp=loc[a]+(loc[a,1]/np.where(cr,loc[a,1]-loc[b,1],1.))[:,None]*(loc[b]-loc[a])
        bl=self.blade;cr&=(cp[:,0]>=bl['x_min'])&(cp[:,0]<=bl['x_max'])
        self._straddle=int(np.count_nonzero(cr))
