"""Synthetic deformable tissue with a declared, predefined fracture seam.

This is a mass-spring surrogate, NOT calibrated chicken biomechanics or FEM.
All cutting forces act on the knife and opposite tissue nodes; energy spent by
the knife against fracture traction drives irreversible seam damage.
"""
import numpy as np

class Tissue:
    def __init__(self, cfg):
        self.cfg=cfg
        rng=np.random.default_rng(cfg.seed)
        shift=rng.uniform(-cfg.position_jitter,cfg.position_jitter,2)
        self.center=np.array([cfg.center_x+shift[0],cfg.center_y+shift[1],cfg.table_z])
        # Orientation offset of the specimen about world z (declared pose
        # disturbance); 0 keeps the original world-aligned seam.
        self.yaw=cfg.tissue_yaw+(rng.uniform(-cfg.yaw_jitter,cfg.yaw_jitter) if cfg.yaw_jitter>0 else 0.)
        cy,sy=np.cos(self.yaw),np.sin(self.yaw);R=np.array([[cy,-sy,0],[sy,cy,0],[0,0,1]])
        pts=[]; self.index={}
        for side in (0,1):
            ys=np.linspace(-cfg.width/2,-0.001,cfg.ny_half) if side==0 else np.linspace(0.001,cfg.width/2,cfg.ny_half)
            for ix,x in enumerate(np.linspace(-cfg.length/2,cfg.length/2,cfg.nx)):
                for iy,y in enumerate(ys):
                    for iz,z in enumerate(np.linspace(cfg.node_radius,cfg.node_radius+cfg.height,cfg.nz)):
                        self.index[side,ix,iy,iz]=len(pts)
                        pts.append(self.center+R@np.array([x,y,z]))
        self.rest=np.asarray(pts); self.n=len(pts)
        edges=[]
        # 13 positive half-neighborhood offsets: edges + shear + body diagonals.
        offsets=[(dx,dy,dz) for dx in (-1,0,1) for dy in (-1,0,1) for dz in (-1,0,1)
                 if (dx,dy,dz)>(0,0,0)]
        for (s,x,y,z),i in self.index.items():
            for dx,dy,dz in offsets:
                j=self.index.get((s,x+dx,y+dy,z+dz))
                if j is not None: edges.append((i,j))
        self.edges=np.array(edges,dtype=int)
        self.rest_lengths=np.linalg.norm(self.rest[self.edges[:,1]]-self.rest[self.edges[:,0]],axis=1)
        self.seams=np.array([(self.index[0,x,cfg.ny_half-1,z],self.index[1,x,0,z])
                             for x in range(cfg.nx) for z in range(cfg.nz)],dtype=int)
        self.seam_rest=np.linalg.norm(self.rest[self.seams[:,1]]-self.rest[self.seams[:,0]],axis=1)
        self.area=cfg.length*cfg.height/len(self.seams)
        self.critical_energy=cfg.fracture_gc*self.area
        self.reset()

    def reset(self):
        self.energy=np.zeros(len(self.seams)); self.damage=np.zeros(len(self.seams))
        self.last_knife_force=np.zeros(3); self.last_knife_torque=np.zeros(3); self.last_power=0.0
        self.traction=np.zeros((len(self.seams),2))

    def process_zone_energy(self):
        """Recoverable elastic energy stored in the process zone (J)."""
        return float(np.sum(self.traction**2)/(2*self.cfg.process_stiffness))

    def elastic_forces(self, p, v):
        out=np.zeros_like(p)
        def scatter(edges,rest,k,c,scale):
            a,b=edges.T; delta=p[b]-p[a]; length=np.linalg.norm(delta,axis=1)
            direction=delta/np.maximum(length[:,None],1e-12)
            rel=np.sum((v[b]-v[a])*direction,axis=1)
            f=(scale*(k*(length-rest)+c*rel))[:,None]*direction
            np.add.at(out,a,f); np.add.at(out,b,-f)
        scatter(self.edges,self.rest_lengths,self.cfg.spring_k,self.cfg.spring_c,1.0)
        scatter(self.seams,self.seam_rest,self.cfg.seam_k,self.cfg.spring_c,1-self.damage)
        return out

    def cutting_forces(self,p,v,knife_pos,knife_vel,knife_rotation,dt,enabled=True,knife_omega=None):
        """Return world node forces and world knife force at edge-center.

        The declared cutting domain is a narrow, approximately world-aligned
        seam. Off-seam poses must be stopped by the execution guard. There is
        no claim of arbitrary volumetric blade contact in this first version.
        """
        cfg=self.cfg; node=np.zeros_like(p); total=np.zeros(3)
        self.last_power=0.0;self.last_knife_torque=np.zeros(3)
        if not enabled:
            self.traction[:]=0.; self.last_knife_force=total; return node,total
        a,b=self.seams.T; mid=(p[a]+p[b])/2; vmid=(v[a]+v[b])/2
        local=(mid-knife_pos)@knife_rotation
        # Edge passes through a narrow process zone; no damage just from time.
        active=(np.abs(local[:,0])<=cfg.knife_half_length)&(np.abs(local[:,1])<=cfg.seam_tolerance)&(np.abs(local[:,2])<=cfg.cut_band)&(self.damage<1)
        # Links outside the process zone carry no traction (elastic state reset).
        self.traction[~active]=0.
        s=cfg.slice_factor;rs=np.sqrt(s);k=cfg.process_stiffness
        for j in np.flatnonzero(active):
            point_velocity=knife_vel if knife_omega is None else knife_vel+np.cross(knife_omega,mid[j]-knife_pos)
            rv=(point_velocity-vmid[j])@knife_rotation
            # Smooth spatial weight, finite positive fracture energy per area.
            w=max(0.,1-abs(local[j,2])/cfg.cut_band)
            magnitude=cfg.fracture_gc*self.area/cfg.process_length*w
            # Elastoplastic (return-mapping) process zone. Scaled coordinates
            # tau=(f_x/sqrt(s), f_z), eta=(sqrt(s) dx, dz) make the original
            # rate-independent dissipation potential M*sqrt(s vx^2+vz^2)
            # isotropic: yield |tau|<=M, elastic tau=-k*eta. Steady slip gives
            # exactly the original traction; k->inf recovers the rigid-plastic
            # law. Unlike the explicit velocity-sign law, the traction cannot
            # flip within one step, so it does not chatter at 2*dt.
            eta=np.array([rs*rv[0],rv[2]])*dt
            trial=self.traction[j]-k*eta
            # Unilateral: the zone resists downward knife motion only.
            trial[1]=max(trial[1],0.)
            norm=float(np.hypot(*trial))
            if norm>magnitude:
                new=trial*(magnitude/norm) if norm>0 else trial*0.
                work=magnitude*(norm-magnitude)/k
            else:
                new=trial;work=0.
            remaining=max(0.,self.critical_energy-self.energy[j])
            work=min(work,remaining)
            self.traction[j]=new
            f_local=np.array([rs*new[0],0.,new[1]])
            f=f_local@knife_rotation.T
            total+=f; node[a[j]]-=f/2; node[b[j]]-=f/2
            self.last_knife_torque+=np.cross(mid[j]-knife_pos,f)
            self.energy[j]=min(self.critical_energy,self.energy[j]+work)
            self.damage[j]=min(1.,self.energy[j]/self.critical_energy)
            if self.damage[j]>1-1e-10: self.damage[j]=1.;self.traction[j]=0.
            self.last_power+=work/dt
        self.last_knife_force=total.copy()
        return node,total

    @property
    def broken_fraction(self):
        return float(np.mean(self.damage>=1))

    @property
    def separated(self):
        return bool(np.all(self.damage>=1))

    def surface(self,side):
        """Triangles for each lobe separately: no cross-seam skin faces."""
        c=self.cfg; ids=[]; lookup={}; faces=[]
        for key,i in self.index.items():
            if key[0]==side: lookup[key[1:]]=len(ids);ids.append(i)
        # six sides of a structured block, each divided into triangles
        dims=[c.nx,c.ny_half,c.nz]
        for axis in range(3):
            other=[i for i in range(3) if i!=axis]
            for value in (0,dims[axis]-1):
                for u in range(dims[other[0]]-1):
                    for w in range(dims[other[1]]-1):
                        quad=[]
                        for du,dw in ((0,0),(1,0),(1,1),(0,1)):
                            coord=[0,0,0];coord[axis]=value;coord[other[0]]=u+du;coord[other[1]]=w+dw
                            quad.append(lookup[tuple(coord)])
                        faces.extend([(quad[0],quad[1],quad[2]),(quad[0],quad[2],quad[3])])
        return ids,np.array(faces,dtype=int)
