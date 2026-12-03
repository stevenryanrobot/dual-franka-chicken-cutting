"""Contracts of the path-A fillet tissue (synthetic parameters)."""
import numpy as np
import pytest
from dualcut.config import Config
from dualcut.fillet_tissue import FilletTissue
from dualcut.skills import rot_z

def make(**kw):
    return FilletTissue(Config(tissue_model='fillet',**kw))

def sweep(t,y0=0.,yaw=0.,speed=.01,dt=1e-3,x0=None,z_end=None,slice_amp=0.):
    """Kinematic knife sweep through rigid (rest) nodes: blade plane through
    (x0,y0) with edge direction rot_z(yaw) x, from above the top to below the
    bottom. Returns per-step knife force history."""
    p=t.rest.copy();v=np.zeros_like(p);R=rot_z(yaw)
    cx=t.center[0] if x0 is None else x0
    z=p[:,2].max()+.01;zb=t.rest[:,2].min()-.006 if z_end is None else z_end
    F=[];j=0
    while z>zb:
        xs=slice_amp*np.sin(2*np.pi*j*dt)
        kp=np.array([cx,y0,z])+R@np.array([xs,0,0]);kv=np.array([0,0,-speed])
        _,f=t.cutting_forces(p,v,kp,kv,R,dt,True);F.append(f.copy());z-=speed*dt;j+=1
    return np.array(F)

def crossing_points(t,mask):
    a,b=t.edges[mask].T;tt=t.cross_t[mask][:,None]
    return t.rest[a]+tt*(t.rest[b]-t.rest[a])

def test_mass_and_geometry_are_fillet_sized():
    t=make();ext=np.ptp(t.rest,0)
    assert .15<ext[1]<.18 and .07<ext[0]<.09 and .018<ext[2]<.03
    assert abs(t.node_mass.sum()-t.mass)<1e-12 and .1<t.mass<.25
    assert len(t.edges)>1500 and 200<=t.n<=500

def test_elastic_forces_balance_and_damping_dissipates():
    t=make();rng=np.random.default_rng(0)
    p=t.rest+rng.normal(0,.002,t.rest.shape);v=rng.normal(0,.05,t.rest.shape)
    f=t.elastic_forces(p,v)
    assert np.allclose(f.sum(0),0,atol=1e-10)
    assert np.allclose(np.cross(p,f).sum(0),0,atol=1e-10)
    fd=t.elastic_forces(p,v)-t.elastic_forces(p,np.zeros_like(v))
    assert np.sum(fd*v)<0      # link damping only removes energy

def test_cutting_action_reaction_force_and_torque():
    t=make();p=t.rest.copy();v=np.zeros_like(p);R=rot_z(.1)
    kp=np.array([t.center[0],t.center[1],p[:,2].max()-.008])
    for _ in range(5):
        node,kf=t.cutting_forces(p,v,kp,np.array([.003,0,-.01]),R,1e-3,True)
    assert np.linalg.norm(kf)>0
    assert np.allclose(node.sum(0)+kf,0,atol=1e-12)
    torque_nodes=np.cross(p-kp,node).sum(0)
    assert np.allclose(torque_nodes+t.last_knife_torque,0,atol=1e-12)

def test_zero_relative_motion_does_no_damage():
    t=make();sweep(t,z_end=t.rest[:,2].max()-.008)       # knife parked mid-depth
    e0=t.energy.copy();p=t.rest.copy();v=np.zeros_like(p)
    kp=np.array([t.center[0],0,t.rest[:,2].max()-.008-.01*1e-3])
    for _ in range(2000):t.cutting_forces(p,v,kp,np.zeros(3),np.eye(3),1e-3,True)
    assert np.allclose(t.energy,e0,atol=1e-15)

def test_no_damage_where_blade_does_not_pass():
    t=make()
    sweep(t,x0=t.center[0]+.20)        # beside the fillet (edge does not reach it)
    sweep(t,z_end=t.rest[:,2].max()+t.cfg.fl_band+.001)  # stops just above the top surface (beyond the process band)
    assert t.energy.sum()==0 and not t.broken.any()

@pytest.mark.parametrize('y0,yaw',[(0.,0.),(.01,0.),(0.,np.deg2rad(10))])
def test_cut_follows_the_knife(y0,yaw):
    t=make();sweep(t,y0=t.center[1]+y0,yaw=yaw,speed=.02,slice_amp=0)
    assert t.separated
    b=t.broken;cp=crossing_points(t,b)
    n=rot_z(yaw)@np.array([0,1,0.])
    off=(cp-np.array([t.center[0],t.center[1]+y0,0]))@n
    # every broken link was crossed by the blade plane (within its thickness)
    assert np.max(np.abs(off))<2e-3
    # and links crossing the plane far from it are intact
    a,c=t.edges.T;da=(t.rest[a]-[t.center[0],t.center[1]+y0,0])@n;dc=(t.rest[c]-[t.center[0],t.center[1]+y0,0])@n
    assert not np.any(b&((da>.003)&(dc>.003)|(da<-.003)&(dc<-.003)))

def test_offset_cut_moves_with_knife():
    t0=make();sweep(t0,y0=t0.center[1]);t1=make();sweep(t1,y0=t1.center[1]+.01)
    y0=np.median(crossing_points(t0,t0.broken)[:,1]);y1=np.median(crossing_points(t1,t1.broken)[:,1])
    assert abs((y1-y0)-.01)<1.5e-3
    assert not np.array_equal(t0.broken,t1.broken)

def test_anisotropy_across_vs_along_fibre():
    """Across the fibre (blade plane normal along the long axis) severs links
    aligned with the fibre, which carry the larger fracture energy."""
    ta=make();sweep(ta,yaw=0.)                     # cut across the long axis
    tb=make();sweep(tb,yaw=np.pi/2,x0=tb.center[0]+.0)   # along the long axis
    ga=ta.gc[ta.broken].mean();gb=tb.gc[tb.broken].mean()
    assert ga>1.15*gb
    assert ta.cos_fiber[ta.broken].mean()>tb.cos_fiber[tb.broken].mean()

def test_volume_term_resists_compression_and_inversion():
    t=make();p=t.rest.copy();z0=p[:,2].min()
    q=p.copy();q[:,2]=z0+.7*(p[:,2]-z0)                  # squash 30 %
    f=t.elastic_forces(q,np.zeros_like(q))
    # net virtual work of restoring forces along the expansion direction > 0
    assert np.sum(f[:,2]*(q[:,2]-z0))>0
    t2=make();t2.k[:]=0;t2.tet_kappa[1:]=0            # volume term of tet 0 only
    T=t2.tets[0];q=t2.rest.copy();c=q[T].mean(0)
    cf=q[T[1:]].mean(0);q[T[0]]=cf+(cf-q[T[0]])*.5      # push vertex through the opposite face: inverted tet
    f=t2.elastic_forces(q,np.zeros_like(q))
    vol=lambda x:np.dot(x[1]-x[0],np.cross(x[2]-x[0],x[3]-x[0]))/6
    assert vol(q[T])<0
    g0=np.array([(vol(q[T]+np.outer([1,0,0,0],e*1e-7))-vol(q[T]))/1e-7 for e in np.eye(3)])
    assert np.dot(f[T[0]],g0)>0                       # force increases the signed volume

def test_connected_components_separation():
    t=make();a,b=t.edges.T;y=t.rest[:,1]-t.center[1]
    crossing=np.flatnonzero((y[a]>=0)!=(y[b]>=0))
    t.damage[crossing]=1.;assert t.separated
    t2=make();t2.damage[crossing[3:]]=1.;assert not t2.separated   # 3 links left: still one piece
    t3=make();tip=t3.rest[:,1]-t3.center[1]>.07
    cut=np.flatnonzero(tip[a]!=tip[b]);t3.damage[cut]=1.
    n,lab,frac=t3.components();assert n>=2 and not t3.separated    # tip piece < 15 % mass

@pytest.mark.slow
def test_rest_five_seconds_stable():
    from dualcut.simulation import Simulation
    with Simulation(Config(tissue_model='fillet')) as sim:
        p0,_=sim.nodes();sim.step_many(5.)
        p,v=sim.nodes()
        assert np.max(np.linalg.norm(p-p0,axis=1))<.002
        assert np.max(np.abs(v))<.005 and sim.tissue.energy.sum()==0 and not sim.tissue.separated

@pytest.mark.slow
def test_cut_line_not_biased_by_support_pad_occlusion():
    """RGB-D: once the pad covers the thick end the visible centroid shifts
    ~2 cm; the executed cut line must stay at the pre-contact estimate
    (through the meat's centroid along the long axis, within 8 mm)."""
    from dualcut.simulation import Simulation
    from dualcut.skills import SkillExecutor,seam_frame
    with Simulation(Config()) as sim:
        ex=SkillExecutor(sim,'rgbd','force')
        for k in ('observe','stabilize','align'):assert ex.execute(k).status=='OK'
        p,_=sim.nodes();m=sim.tissue.mass_lumped;mc=(m[:,None]*p).sum(0)/m.sum()
        _,n,_=seam_frame(ex.observation)
        assert abs(float((np.array(ex.observation.center)-mc[:2])@n))<.008
        kp,_=sim.right.pose();assert abs(float((kp[:2]-mc[:2])@n))<.008

@pytest.mark.slow
@pytest.mark.parametrize('dt',[.001,.0005])
def test_knife_held_still_in_process_zone_does_no_fracture_work_dynamic(dt):
    """Dynamic version of the zero-motion test (found by the Isaac port,
    cut_w3): knife edge parked 0.5 mm above the local top of the meat, links
    inside the process band, cutting enabled for 2 s, no commanded motion ->
    no fracture work (explicit-integration chatter must not do plastic work)."""
    from dualcut.simulation import Simulation
    from dualcut.skills import SkillExecutor,seam_frame,rot_z
    with Simulation(Config(dt=dt)) as sim:
        ex=SkillExecutor(sim,'oracle','force');ex.execute('observe');ex.do_align()
        o=ex.observation;_,_,yaw=seam_frame(o);t=sim.tissue;bl=t.blade
        p,_=sim.nodes();kp,R=sim.right.pose();loc=(p-kp)@R
        under=(np.abs(loc[:,1])<.004)&(loc[:,0]>bl['x_min'])&(loc[:,0]<bl['work'][1])
        ex.move(sim.right,[o.center[0],o.center[1],float(p[under,2].max())+.0005],duration=1.5,rotation=rot_z(yaw))
        sim.cut_enabled=True;e0=t.energy.sum()
        for _ in range(round(2./ex.dt)):ex.tick('hold')
        assert t.energy.sum()-e0<1e-6*t.critical_energy.min()

@pytest.mark.slow
def test_retry_after_unverified_cut_follows_executed_line():
    """After a verify that says 'not separated', the next observe keeps the
    line that was actually cut (no new parallel line)."""
    from dualcut.simulation import Simulation
    from dualcut.skills import SkillExecutor
    with Simulation(Config(cut_timeout=3.)) as sim:
        ex=SkillExecutor(sim,'rgbd','force')
        for k in ('observe','stabilize','align','cut','retract'):assert ex.execute(k).status=='OK'
        line=ex.executed_line;r=ex.execute('verify')
        assert r.status=='OK' and ex.state=='RETRACTED'          # 3 s stroke: not separated
        assert ex.execute('observe').status=='OK'
        assert ex.observation.center==line.center and ex.observation.direction==line.direction
