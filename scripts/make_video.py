#!/usr/bin/env python3
"""Presentation video of a REAL dynamic MuJoCo episode (no pre-recorded motion).

Layout 1280x720 @ 25 fps (1 video second = 1 simulated second):
  left   close oblique showcase camera (display only; the two tissue halves are
         tinted differently in this view only, the perception camera is unchanged)
  right  the actual perception camera RGB and depth used by the RGB-D pipeline
  bottom live strip chart from the simulated wrist F/T sensors and the
         evaluator fracture graph (evaluator data is labelled; not fed to control)
"""
import argparse,json,subprocess,time
from pathlib import Path
import numpy as np,cv2,mujoco as mj
from dualcut.config import Config
from dualcut.simulation import Simulation,SimulationError
from dualcut.skills import SkillExecutor
from dualcut.agent import RulePlanner,validate_choice
from dualcut.vision import observe

W,H,FPS=1280,720,25
SCEN={'nominal':{},
      'slip_recover':{'dist_push_start':13.,'dist_push_duration':.4,'dist_push_force':3.5},
      'occlusion_recover':{'dist_occlusion_start':13.,'dist_occlusion_duration':2.5}}

class Presenter:
    def __init__(self,sim,ex,out,title):
        self.sim=sim;self.ex=ex;self.title=title;m=sim.model
        m.vis.global_.offwidth=max(m.vis.global_.offwidth,W);m.vis.global_.offheight=max(m.vis.global_.offheight,H)
        self.r=mj.Renderer(m,480,848);c=sim.cfg;look=np.array([c.center_x,0,c.table_z+.02]);pos=np.array([.74,.10,.34])
        self.cam=mj.MjvCamera();self.cam.type=mj.mjtCamera.mjCAMERA_FREE;d=pos-look
        self.cam.lookat[:]=look;self.cam.distance=float(np.linalg.norm(d))
        self.cam.azimuth=float(np.degrees(np.arctan2(-d[1],-d[0])));self.cam.elevation=float(-np.degrees(np.arcsin(d[2]/np.linalg.norm(d))))
        self.hist=[];self.ff=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),
            '-i','-','-c:v','libx264','-pix_fmt','yuv420p','-crf','20','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
        self.frames=0;self.banner=None

    def frame(self,sim):
        s=sim;m=s.model;skin=m.skin_rgba.copy()
        m.skin_rgba[0]=[.93,.55,.50,1];m.skin_rgba[1]=[.98,.78,.55,1]
        self.r.update_scene(s.data,camera=self.cam);show=self.r.render().copy();m.skin_rgba[:]=skin
        rgb=s.render('top');depth=s.render('top',True)
        dep=cv2.applyColorMap((255*np.clip((depth-.35)/.35,0,1)).astype(np.uint8),cv2.COLORMAP_TURBO)[:,:,::-1]
        canvas=np.full((H,W,3),18,np.uint8);canvas[:480,:848]=show
        canvas[0:240,880:1200]=cv2.resize(rgb,(320,240),interpolation=cv2.INTER_AREA)
        canvas[240:480,880:1200]=cv2.resize(dep,(320,240),interpolation=cv2.INTER_AREA)
        kf=s.contact_force(s.right,False);hf=s.contact_force(s.left,False);t=float(s.data.time)
        self.hist.append((t,kf[2],hf[2],s.tissue.broken_fraction))
        put=lambda img,txt,xy,sc=.5,col=(235,235,235),th=1:cv2.putText(img,txt,xy,cv2.FONT_HERSHEY_SIMPLEX,sc,col,th,cv2.LINE_AA)
        put(canvas,'perception camera RGB',(884,16),.45);put(canvas,'perception depth (0.35-0.70 m)',(884,256),.45)
        put(canvas,self.title,(10,22),.6,(255,255,255),2)
        skill=self.ex.current_skill or '-';phase=self.ex.phase
        put(canvas,f't = {t:6.2f} s   skill: {skill}   phase: {phase}',(10,46),.55)
        put(canvas,f'knife wrist Fz {kf[2]:+.2f} N   support wrist Fz {hf[2]:+.2f} N',(10,68),.55)
        put(canvas,f'[evaluator only] seam links broken: {100*s.tissue.broken_fraction:.0f}%',(10,90),.5,(255,215,120))
        if self.banner:put(canvas,self.banner,(10,470),.6,(120,255,160),2)
        put(canvas,'MuJoCo 4.1 real dynamic sim | synthetic tissue, predefined seam | halves tinted for display',(10,458-26),.42,(200,200,200))
        self.chart(canvas[488:712,10:1270]);self.ff.stdin.write(canvas.tobytes());self.frames+=1

    def chart(self,img):
        h,w=img.shape[:2];img[:]=28;a=np.array(self.hist);T=max(30.,a[-1,0]*1.08);fmax=3.
        X=lambda t:(t/T*(w-60)+50).astype(int);Y=lambda f:(h-20-(f/fmax)*(h-40)).astype(int)
        for f in (0,1,2,3):
            y=int(Y(np.array(f)));cv2.line(img,(50,y),(w-10,y),(60,60,60),1);cv2.putText(img,f'{f} N',(5,y+4),cv2.FONT_HERSHEY_SIMPLEX,.4,(180,180,180),1)
        for tt in range(0,int(T)+1,5):
            x=int(X(np.array(tt)));cv2.putText(img,f'{tt}s',(x-8,h-5),cv2.FONT_HERSHEY_SIMPLEX,.35,(160,160,160),1)
        x=X(a[:,0])
        for col,yv,lab,ly in (((255,120,90),Y(np.clip(a[:,1],0,fmax)),'knife wrist Fz (N)',14),((90,180,255),Y(np.clip(a[:,2],0,fmax)),'support wrist Fz (N)',30),
                              ((255,215,120),Y(a[:,3]*fmax),'broken fraction (x3 N scale, evaluator)',46)):
            cv2.polylines(img,[np.c_[x,yv].astype(np.int32)],False,col,2,cv2.LINE_AA);cv2.putText(img,lab,(w-330,ly),cv2.FONT_HERSHEY_SIMPLEX,.45,col,1,cv2.LINE_AA)

    def close(self):self.ff.stdin.close();self.ff.wait();self.r.close()

def present_spread(ex,P):
    """Presentation-only step AFTER the task completed: the support arm presses
    its half again and pulls it 30 mm away so the cut is easy to see. Real
    dynamics; not part of the task or its success criterion."""
    from dualcut.skills import seam_frame
    P.banner='presentation step (after COMPLETE): support arm pulls its half 30 mm away'
    ex.observation=observe(ex.sim,'rgbd' if ex.vision=='rgbd' else 'oracle');ex.do_stabilize()
    _,n,_=seam_frame(ex.observation);base=ex.hold_ref[:2].copy();m=round(3./ex.dt)
    for j in range(m):ex.hold_ref[:2]=base-.03*min(1.,(j+1)/(.8*m))*n;ex.tick('presentation_spread')
    for _ in range(round(1./ex.dt)):ex.tick('presentation_spread')
    ex.holding=False;p,_=ex.sim.left.pose();ex.move(ex.sim.left,[p[0],p[1],p[2]+.06],duration=2.)
    for _ in range(round(1./ex.dt)):ex.tick('presentation_hold')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--scenario',choices=list(SCEN),default='nominal');ap.add_argument('--vision',default='rgbd')
    ap.add_argument('--out',required=True);ap.add_argument('--no-spread',action='store_true');a=ap.parse_args()
    cfg=Config.load(**SCEN[a.scenario]);out=Path(a.out);sim=Simulation(cfg);t0=time.perf_counter()
    title={'nominal':'Dual Franka cutting: RGB-D seam tracking + wrist force feedback',
           'slip_recover':'Disturbance: tissue pushed 3.5 N at t=13 s -> slip -> explicit RECOVER',
           'occlusion_recover':'Disturbance: markers occluded 2.5 s -> vision lost -> explicit RECOVER'}[a.scenario]
    ex=SkillExecutor(sim,a.vision,'force',frame_every=round(cfg.control_hz/FPS));P=Presenter(sim,ex,out,title);ex.callback=P.frame
    planner=RulePlanner(cfg.max_recoveries);events=[]
    for _ in range(cfg.max_agent_steps):
        snap=ex.snapshot();choice=planner.choose(snap);validate_choice({'skill':choice},snap['allowed_skills'])
        r=ex.execute(choice);events.append(r.dump());print(f'{r.sim_time:6.2f}s {choice:10s} {r.status:8s} {r.detail}',flush=True)
        if r.status=='FAILED':P.banner=f'FAULT: {r.detail[:60]}'
        elif choice=='recover':P.banner='RECOVERED: knife withdrawn, re-observed, re-grasped'
        elif choice=='verify':P.banner=('VISION: '+r.detail.split('->')[-1].strip())[:80]
        if ex.state in ('COMPLETE','ABORTED'):break
    success=ex.state=='COMPLETE' and sim.tissue.separated
    summary={'scenario':a.scenario,'overrides':SCEN[a.scenario],'vision':a.vision,'success':success,'state':ex.state,
             'vision_verified':any(v['decision'] for v in ex.verify_log if v['mode']=='vision_probe'),'verify_log':ex.verify_log,
             'recover_log':ex.recover_log,'events':events,'peak_force_norm_N':sim.peak_force,'sim_seconds_task':float(sim.data.time),
             'broken_fraction':sim.tissue.broken_fraction,'config_sha256':cfg.digest()}
    if success and not a.no_spread:present_spread(ex,P)
    P.close();summary['frames']=P.frames;summary['wall_seconds']=time.perf_counter()-t0;summary['video_seconds']=P.frames/FPS
    out.with_suffix('.json').write_text(json.dumps(summary,indent=2)+'\n');print(json.dumps({k:summary[k] for k in ('success','vision_verified','peak_force_norm_N','frames','video_seconds')}))
