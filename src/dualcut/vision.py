from dataclasses import dataclass,asdict
import numpy as np

class ObservationError(RuntimeError):pass

MAX_SEAM_YAW_SIN=.45

@dataclass
class Observation:
    center: list
    surface_z: float
    direction: list
    confidence: float
    mode: str
    timestamp: float
    # Support pad placement: centre offset along -n from the cut line, and the
    # observed top-surface height under the pad (None -> surface_z).
    support_offset: float = .027
    support_z: float = None
    def dump(self):return asdict(self)

def unproject(pixels,depth,fovy,cam_pos,cam_R):
    h,w=depth.shape;fy=.5*h/np.tan(np.deg2rad(fovy)/2);fx=fy
    pixels=np.asarray(pixels);u=pixels[:,0];v=pixels[:,1]
    z=depth[v.astype(int),u.astype(int)]
    # MuJoCo camera looks along -z, image row increases downward.
    camera=np.stack([(u-(w-1)/2)/fx*z,-(v-(h-1)/2)/fy*z,-z],axis=1)
    return camera@np.asarray(cam_R).reshape(3,3).T+np.asarray(cam_pos)

def marker_points(rgb,depth,fovy,cam_pos,cam_R,workspace=None):
    """World points of the cyan fiducial pixels (camera output + calibration only)."""
    a=rgb.astype(float)
    mask=(a[:,:,1]>110)&(a[:,:,2]>110)&(a[:,:,0]<.65*np.minimum(a[:,:,1],a[:,:,2]))
    y,x=np.nonzero(mask & np.isfinite(depth) & (depth>0)&(depth<3))
    if len(x)<12:raise ObservationError('OBSERVATION_UNCERTAIN: cyan cut markers not visible')
    pts=unproject(np.c_[x,y],depth,fovy,cam_pos,cam_R)
    if workspace is not None:
        low,high=workspace;pts=pts[np.all((pts>=low)&(pts<=high),axis=1)]
    if len(pts)<12:raise ObservationError('OBSERVATION_UNCERTAIN: no markers inside calibrated workspace')
    return pts

def robust_line_points(pts,max_offset=.005,max_along=.09):
    """Two-pass line fit: drop stray pixels far from the fiducial line."""
    keep=np.ones(len(pts),bool)
    for _ in range(2):
        center=np.median(pts[keep],axis=0);_,_,vh=np.linalg.svd(pts[keep]-center,full_matrices=False)
        rel=pts-center;along=rel@vh[0];perp=np.linalg.norm(rel-np.outer(along,vh[0]),axis=1)
        keep=(perp<=max_offset)&(np.abs(along)<=max_along)
        if keep.sum()<12:raise ObservationError('OBSERVATION_UNCERTAIN: marker line not consistent')
    return pts[keep]

def estimate_marker(rgb,depth,fovy,cam_pos,cam_R,timestamp,workspace=None,marker_offset=0.):
    pts=robust_line_points(marker_points(rgb,depth,fovy,cam_pos,cam_R,workspace))
    center=np.median(pts,axis=0);centered=pts-center
    _,_,vh=np.linalg.svd(centered,full_matrices=False);direction=vh[0];direction[2]=0
    direction/=np.linalg.norm(direction)
    if direction[0]<0:direction=-direction
    # Knife and support align to the observed seam yaw; beyond ~27 deg the
    # fixed-base arms are not validated, so stop instead of guessing.
    if abs(direction[1])>MAX_SEAM_YAW_SIN:raise ObservationError('UNSUPPORTED_SEAM_ORIENTATION')
    # Visible fiducial line is parallel to, and offset from, the blade path
    # along the in-plane seam normal. The offset is a declared fixture
    # calibration, not a simulator pose query.
    normal=np.array([-direction[1],direction[0],0.])
    center=center-marker_offset*normal
    return Observation(center[:2].tolist(),float(center[2]-.0045),direction.tolist(),min(1.,len(pts)/100), 'rgbd',timestamp)

def camera_inputs(sim):
    rgb=sim.render('top');depth=sim.render('top',True);cam=sim.model.camera('top').id
    c=sim.cfg;workspace=(np.array([c.center_x-.2,-.15,c.table_z-.005]),np.array([c.center_x+.2,.15,c.table_z+.09]))
    return rgb,depth,sim.model.cam_fovy[cam],sim.data.cam_xpos[cam].copy(),sim.data.cam_xmat[cam].copy(),workspace

def observe_marker_points(sim):
    rgb,depth,fovy,pos,R,workspace=camera_inputs(sim)
    return robust_line_points(marker_points(rgb,depth,fovy,pos,R,workspace))

def meat_points(rgb,depth,fovy,cam_pos,cam_R,workspace,table_z):
    """Markerless segmentation: pink, saturated pixels whose unprojected
    point is above the board (camera output + calibration only)."""
    a=rgb.astype(float);r,g,b=a[:,:,0],a[:,:,1],a[:,:,2]
    mask=(r>90)&(r-b>18)&(b>.45*r)&(g>.45*r)&(g<.97*r)
    y,x=np.nonzero(mask&np.isfinite(depth)&(depth>0)&(depth<3))
    if len(x)<200:raise ObservationError('OBSERVATION_UNCERTAIN: chicken not visible')
    pts=unproject(np.c_[x,y],depth,fovy,cam_pos,cam_R)
    low,high=workspace;pts=pts[np.all((pts>=low)&(pts<=high),axis=1)]
    pts=pts[pts[:,2]>table_z+.003]
    if len(pts)<200:raise ObservationError('OBSERVATION_UNCERTAIN: no chicken surface inside calibrated workspace')
    return pts

def fillet_frame(pts):
    """Cut line across the long axis through the centroid of the visible
    top surface (PCA in the board plane)."""
    xy=pts[:,:2];c=xy.mean(0);_,_,vh=np.linalg.svd(xy-c,full_matrices=False)
    long=vh[0];d=np.array([-long[1],long[0]])
    if d[0]<0:d=-d
    return c,d,np.array([-d[1],d[0]])

def estimate_fillet(pts,timestamp,mode,support_offset,pad_half=.02):
    c,d,n=fillet_frame(pts)
    if abs(d[1])>MAX_SEAM_YAW_SIN:raise ObservationError('UNSUPPORTED_SEAM_ORIENTATION')
    u=(pts[:,:2]-c)@n
    band=np.abs(u)<.01
    if band.sum()<20:raise ObservationError('OBSERVATION_UNCERTAIN: cut line region not visible')
    # Centre the cut point on the visible chord across the cut line, so the
    # chord sits in the middle of the blade's straight working section.
    al=(pts[band,:2]-c)@d;lo,hi=np.percentile(al,[1,99]);c=c+.5*(lo+hi)*d;u=(pts[:,:2]-c)@n
    surface=float(np.percentile(pts[band,2],90))
    pad=(u<-(support_offset-pad_half))&(u>-(support_offset+pad_half))
    support=float(np.percentile(pts[pad,2],90)) if pad.sum()>=20 else surface
    return Observation(c.tolist(),surface,[float(d[0]),float(d[1]),0.],min(1.,len(pts)/2000),mode,timestamp,
                       float(support_offset),support)

def fillet_line_surface(pts,center,d,half=.01):
    """Top-surface height (90th pct) of visible meat within `half` of the cut
    line through `center` along d (xy)."""
    d=np.asarray(d,float)[:2];n=np.array([-d[1],d[0]])
    band=np.abs((pts[:,:2]-np.asarray(center))@n)<half
    if band.sum()<20:raise ObservationError('OBSERVATION_UNCERTAIN: cut line region not visible')
    return float(np.percentile(pts[band,2],90))

def observe_meat_points(sim):
    rgb,depth,fovy,pos,R,workspace=camera_inputs(sim)
    return meat_points(rgb,depth,fovy,pos,R,workspace,sim.cfg.table_z)

def observe(sim,mode):
    if sim.cfg.tissue_model=='fillet':
        if mode=='oracle':
            # Development mode: simulator truth (node positions), labelled 'oracle'.
            p,_=sim.nodes();top=p[:,2]>np.percentile(p[:,2],40)
            return estimate_fillet(p[top],float(sim.data.time),'oracle',sim.cfg.fl_pad_offset)
        if mode!='rgbd':raise ValueError('Unknown vision mode')
        return estimate_fillet(observe_meat_points(sim),float(sim.data.time),'rgbd',sim.cfg.fl_pad_offset)
    if mode=='oracle':
        # Development mode: reads simulator truth (labelled 'oracle').
        p,_=sim.nodes();c=p.mean(axis=0);t=sim.tissue
        mids=(p[t.seams[:,0]]+p[t.seams[:,1]])/2;_,_,vh=np.linalg.svd(mids-mids.mean(0),full_matrices=False)
        d=vh[0].copy();d[2]=0;d/=np.linalg.norm(d)
        if d[0]<0:d=-d
        return Observation(c[:2].tolist(),float(p[:,2].max()),d.tolist(),1.,'oracle',float(sim.data.time))
    if mode!='rgbd':raise ValueError('Unknown vision mode')
    rgb,depth,fovy,pos,R,workspace=camera_inputs(sim)
    c=sim.cfg;offset=np.linspace(.001,c.width/2,c.ny_half)[c.ny_half//2]
    return estimate_marker(rgb,depth,fovy,pos,R,float(sim.data.time),workspace,offset)
