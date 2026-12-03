from dataclasses import dataclass,asdict
import numpy as np

class ObservationError(RuntimeError):pass

@dataclass
class Observation:
    center: list
    surface_z: float
    direction: list
    confidence: float
    mode: str
    timestamp: float
    def dump(self):return asdict(self)

def unproject(pixels,depth,fovy,cam_pos,cam_R):
    h,w=depth.shape;fy=.5*h/np.tan(np.deg2rad(fovy)/2);fx=fy
    pixels=np.asarray(pixels);u=pixels[:,0];v=pixels[:,1]
    z=depth[v.astype(int),u.astype(int)]
    # MuJoCo camera looks along -z, image row increases downward.
    camera=np.stack([(u-(w-1)/2)/fx*z,-(v-(h-1)/2)/fy*z,-z],axis=1)
    return camera@np.asarray(cam_R).reshape(3,3).T+np.asarray(cam_pos)

def estimate_marker(rgb,depth,fovy,cam_pos,cam_R,timestamp,workspace=None,marker_offset=0.):
    a=rgb.astype(float)
    mask=(a[:,:,1]>110)&(a[:,:,2]>110)&(a[:,:,0]<.65*np.minimum(a[:,:,1],a[:,:,2]))
    y,x=np.nonzero(mask & np.isfinite(depth) & (depth>0)&(depth<3))
    if len(x)<12:raise ObservationError('OBSERVATION_UNCERTAIN: cyan cut markers not visible')
    pts=unproject(np.c_[x,y],depth,fovy,cam_pos,cam_R)
    if workspace is not None:
        low,high=workspace;pts=pts[np.all((pts>=low)&(pts<=high),axis=1)]
    if len(pts)<12:raise ObservationError('OBSERVATION_UNCERTAIN: no markers inside calibrated workspace')
    center=np.median(pts,axis=0);centered=pts-center
    _,_,vh=np.linalg.svd(centered,full_matrices=False);direction=vh[0];direction[2]=0
    direction/=np.linalg.norm(direction)
    if direction[0]<0:direction=-direction
    if abs(direction[1])>.2:raise ObservationError('UNSUPPORTED_SEAM_ORIENTATION')
    # Visible fiducial line is parallel to, and offset from, the blade path.
    # Its offset is a declared fixture calibration, not a simulator pose query.
    center[1]-=marker_offset
    return Observation(center[:2].tolist(),float(center[2]-.0045),direction.tolist(),min(1.,len(pts)/100), 'rgbd',timestamp)

def observe(sim,mode):
    if mode=='oracle':
        p,_=sim.nodes();c=p.mean(axis=0)
        return Observation(c[:2].tolist(),float(p[:,2].max()),[1.,0.,0.],1.,'oracle',float(sim.data.time))
    if mode!='rgbd':raise ValueError('Unknown vision mode')
    rgb=sim.render('top');depth=sim.render('top',True)
    cam=sim.model.camera('top').id
    c=sim.cfg;offset=np.linspace(.001,c.width/2,c.ny_half)[c.ny_half//2]
    workspace=(np.array([c.center_x-.2,-.15,c.table_z-.005]),np.array([c.center_x+.2,.15,c.table_z+.09]))
    return estimate_marker(rgb,depth,sim.model.cam_fovy[cam],sim.data.cam_xpos[cam],sim.data.cam_xmat[cam],float(sim.data.time),workspace,offset)
