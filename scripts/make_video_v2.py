#!/usr/bin/env python3
"""v2 presentation video of a REAL dynamic MuJoCo episode (knife_6 + fillet).

Layout 1280x720 @ 25 fps (1 video second = 1 simulated second):
  top-left   oblique overview camera (display only)
  top-right  close-up of the knife entering the meat (display only)
  bottom     perception camera RGB (what the robot sees) + live chart of the
             wrist F/T sensors (|F|, bias removed) and the evaluator progress
"""
import argparse,json,subprocess,time
from pathlib import Path
import numpy as np,cv2,mujoco as mj
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.skills import SkillExecutor,seam_frame,rot_z
from dualcut.agent import RulePlanner,validate_choice
from dualcut.vision import observe

W,H,FPS=1280,720,25
SCEN={'nominal':{},
      'slip_recover':{'dist_push_start':13.,'dist_push_duration':.2,'dist_push_force':2.5},
      'occlusion_recover':{'dist_occlusion_start':13.,'dist_occlusion_duration':2.5}}

def free_cam(look,pos):
    cam=mj.MjvCamera();cam.type=mj.mjtCamera.mjCAMERA_FREE;d=np.asarray(pos)-np.asarray(look)
    cam.lookat[:]=look;cam.distance=float(np.linalg.norm(d))
    cam.azimuth=float(np.degrees(np.arctan2(-d[1],-d[0])));cam.elevation=float(-np.degrees(np.arcsin(d[2]/np.linalg.norm(d))))
    return cam

class Presenter:
    def __init__(self,sim,ex,out,title,note):
        self.sim=sim;self.ex=ex;self.title=title;self.note=note;m=sim.model;c=sim.cfg
        m.vis.global_.offwidth=max(m.vis.global_.offwidth,W);m.vis.global_.offheight=max(m.vis.global_.offheight,H)
        self.r=mj.Renderer(m,400,640)
        cx,tz=c.center_x,c.table_z
        self.cam_over=free_cam([cx,0,tz+.02],[cx+.30,.21,tz+.23])
        self.cam_close=free_cam([cx,0.,tz+.012],[cx+.17,.045,tz+.06])
        c0=sim.nodes()[0].mean(0)[:2];self.cam_off={id(self.cam_over):np.array([cx,0.])-c0,id(self.cam_close):np.array([cx,0.])-c0}
        self.meat=getattr(sim,'meat',None)
        self.hist=[];self.ff=subprocess.Popen(['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),
            '-i','-','-c:v','libx264','-pix_fmt','yuv420p','-crf','19','-movflags','+faststart',str(out)],stdin=subprocess.PIPE)
        self.frames=0;self.banner=None

    def view(self,cam):
        if self.sim.meat is not None:self.sim.meat.update(self.r,self.sim.nodes()[0])
        self.r.update_scene(self.sim.data,camera=cam)
        return self.r.render().copy()

    def frame(self,sim):
        s=sim;p,_=s.nodes();c=p.mean(0)
        # display cameras follow the meat slowly (it may slide in disturbance runs)
        a=.05;self.look=c[:2] if not hasattr(self,'look') else (1-a)*self.look+a*c[:2]
        for cam,dz in ((self.cam_close,.012),(self.cam_over,.02)):cam.lookat[:2]=self.look+self.cam_off[id(cam)];
        over=self.view(self.cam_over);close=self.view(self.cam_close)
        rgb=s.render('top')
        canvas=np.full((H,W,3),18,np.uint8);canvas[:400,:640]=over;canvas[:400,640:]=close
        canvas[408:648,8:328]=cv2.resize(rgb,(320,240),interpolation=cv2.INTER_AREA)
        kf=s.contact_force(s.right,False);hf=s.contact_force(s.left,False);t=float(s.data.time)
        kn=float(np.linalg.norm(kf));hn=float(np.linalg.norm(hf))
        self.hist.append((t,kn,hn,s.tissue.broken_fraction))
        put=lambda img,txt,xy,sc=.5,col=(235,235,235),th=1:cv2.putText(img,txt,xy,cv2.FONT_HERSHEY_SIMPLEX,sc,col,th,cv2.LINE_AA)
        put(canvas,self.title,(10,22),.6,(255,255,255),2)
        skill=self.ex.current_skill or '-';phase=self.ex.phase
        put(canvas,f't = {t:6.2f} s   skill: {skill}   phase: {phase}',(10,46),.55)
        put(canvas,f'knife wrist |F| {kn:.2f} N (Fz {kf[2]:+.2f})   support wrist |F| {hn:.2f} N',(10,68),.55)
        put(canvas,f'[evaluator only] cut progress {100*s.tissue.broken_fraction:.0f}%  separated: {s.tissue.separated}',(10,90),.5,(255,215,120))
        put(canvas,'close-up',(650,22),.55,(255,255,255),1)
        put(canvas,'perception camera RGB (robot input)',(10,664),.42)
        if self.banner:put(canvas,self.banner,(10,392),.55,(120,255,160),2)
        put(canvas,self.note,(10,700),.42,(200,200,200))
        self.chart(canvas[408:690,340:1272]);self.ff.stdin.write(canvas.tobytes());self.frames+=1

    def chart(self,img):
        h,w=img.shape[:2];img[:]=28;a=np.array(self.hist);T=max(30.,a[-1,0]*1.08);fmax=max(4.,float(np.ceil(a[:,1:3].max())))
        X=lambda t:(t/T*(w-60)+50).astype(int);Y=lambda f:(h-20-(f/fmax)*(h-40)).astype(int)
        for f in range(int(fmax)+1):
            y=int(Y(np.array(f)));cv2.line(img,(50,y),(w-10,y),(60,60,60),1);cv2.putText(img,f'{f} N',(5,y+4),cv2.FONT_HERSHEY_SIMPLEX,.4,(180,180,180),1)
        for tt in range(0,int(T)+1,5):
            x=int(X(np.array(tt)));cv2.putText(img,f'{tt}s',(x-8,h-5),cv2.FONT_HERSHEY_SIMPLEX,.35,(160,160,160),1)
        x=X(a[:,0])
        for col,yv,lab,ly in (((255,120,90),Y(np.clip(a[:,1],0,fmax)),'knife wrist |F| (N, bias removed)',14),((90,180,255),Y(np.clip(a[:,2],0,fmax)),'support wrist |F| (N)',30),
                              ((255,215,120),Y(a[:,3]*fmax),'cut progress (evaluator, full scale = 100 %)',46)):
            cv2.polylines(img,[np.c_[x,yv].astype(np.int32)],False,col,2,cv2.LINE_AA);cv2.putText(img,lab,(w-380,ly),cv2.FONT_HERSHEY_SIMPLEX,.45,col,1,cv2.LINE_AA)

    def close(self):self.ff.stdin.close();self.ff.wait();self.r.close()

def present_spread(ex,P,dist=.03):
    """Presentation-only step AFTER the task completed (not part of the task
    or its success criterion), real dynamics: the support pad holds its half
    again and the knife, lowered back into the cut, pushes the free half
    aside with the blade face (blade side-face contact model). A flat
    friction pad cannot drag a soft half: it shears the top layer and slides
    (measured: pad 29 mm, half 6.6 mm, springs back to 3.8 mm)."""
    P.banner=f'presentation (after COMPLETE, no new fracture): knife pushes free half {dist*1000:.0f} mm aside'
    s=ex.sim;c=ex.c;o=ex.observation           # the observation the cut was executed on
    d,n,yaw=seam_frame(o,c.align_yaw);R=rot_z(yaw);n=np.r_[np.asarray(n)[:2],0.]
    # Re-press the pad where it last held its half (the stored observation is
    # stale after the verify probe dragged that half).
    ex.move(s.left,ex.hold_ref+[0,0,.01],rotation=ex.hold_rot,duration=2.);ex.hold_ref=ex.hold_ref+[0,0,.01]
    ex.holding=True;ex.hold.filtered=0.;ex.hold.velocity=0.
    for _ in range(round(3./ex.dt)):ex.tick('presentation_press')
    k=ex.commanded_pose(s.right)
    ex.move(s.right,[k[0],k[1],c.table_z+.04],rotation=R,duration=1.5)
    # Re-insert along the executed cut with blade-face contact ON and NEW
    # fracture OFF: the closed cut faces are ragged at the tet scale (+-2 mm),
    # so a re-sweep would re-trim ~140 face links (a discretisation artefact).
    # A knife re-entering an existing cut follows it: each node is pushed to
    # the side of the piece it belongs to (fracture-graph components), so no
    # intact link is left straddling the blade.
    p,_=s.nodes();loc=(p-[k[0],k[1],0])@R;_,lab,_=s.tissue.components()
    side=np.where(loc[:,1]>=0,1,-1)
    for L in np.unique(lab):side[lab==L]=1 if loc[lab==L,1].mean()>=0 else -1
    s.tissue.side_override=side
    s.tissue.fracture_enabled=False;s.cut_enabled=True
    ex.move(s.right,[k[0],k[1],c.table_z+.0015],rotation=R,duration=4.)
    b=ex.commanded_pose(s.right)
    ex.move(s.right,b+dist*n,rotation=R,duration=3.)
    for _ in range(round(.5/ex.dt)):ex.tick('presentation_spread')
    ex.move(s.right,b+dist*n+[0,0,.10],rotation=R,duration=2.);s.cut_enabled=False;s.tissue.fracture_enabled=True;s.tissue.side_override=None
    ex.holding=False;p,_=s.left.pose();ex.move(s.left,[p[0],p[1],p[2]+.06],duration=2.)
    for _ in range(round(1.5/ex.dt)):ex.tick('presentation_hold')

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--scenario',choices=list(SCEN),default='nominal');ap.add_argument('--vision',default='rgbd')
    ap.add_argument('--config',default=None);ap.add_argument('--title',default=None);ap.add_argument('--note',default=None)
    ap.add_argument('--out',required=True);ap.add_argument('--no-spread',action='store_true');ap.add_argument('--set',nargs='*',default=[])
    a=ap.parse_args()
    over=dict(SCEN[a.scenario]);over.update(tissue_model='fillet',knife_model='knife6')
    for kv in a.set:
        k,v=kv.split('=');over[k]=v if isinstance(getattr(Config,k),str) else (float(v) if getattr(Config,k) is None or isinstance(getattr(Config,k),float) else type(getattr(Config,k))(v))
    cfg=Config.load(a.config,**over);out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);sim=Simulation(cfg);t0=time.perf_counter()
    title=a.title or {'nominal':'knife_6 + chicken breast: RGB-D cut line + wrist force feedback',
           'slip_recover':'Disturbance: chicken pushed 2.5 N for 0.2 s at t=13 s -> slip -> explicit RECOVER',
           'occlusion_recover':'Disturbance: camera view lost 2.5 s -> explicit RECOVER'}[a.scenario]
    note=a.note or 'MuJoCo 4.1 real dynamic sim | synthetic tet-link chicken model (parameters not calibrated) | knife_6 CC BY 4.0'
    ex=SkillExecutor(sim,a.vision,'force',frame_every=round(cfg.control_hz/FPS));P=Presenter(sim,ex,out,title,note);ex.callback=P.frame
    planner=RulePlanner(cfg.max_recoveries);events=[]
    for _ in range(cfg.max_agent_steps):
        snap=ex.snapshot();choice=planner.choose(snap);validate_choice({'skill':choice},snap['allowed_skills'])
        r=ex.execute(choice);events.append(r.dump());print(f'{r.sim_time:6.2f}s {choice:10s} {r.status:8s} {r.detail}',flush=True)
        if r.status=='FAILED':P.banner=f'FAULT: {r.detail[:60]}'
        elif choice=='recover':P.banner='RECOVERED: knife withdrawn, re-observed, re-grasped'
        elif choice=='verify':P.banner=('VISION: '+r.detail.split('->')[-1].strip())[:80]
        if ex.state in ('COMPLETE','ABORTED'):break
    success=ex.state=='COMPLETE' and sim.tissue.separated
    summary={'scenario':a.scenario,'overrides':over,'vision':a.vision,'success':success,'state':ex.state,
             'vision_verified':any(v['decision'] for v in ex.verify_log if v['mode']=='vision_probe'),'verify_log':ex.verify_log,
             'recover_log':ex.recover_log,'events':events,'peak_force_norm_N':sim.peak_force,'sim_seconds_task':float(sim.data.time),
             'separated':sim.tissue.separated,'meatrender':sim.meat is not None,'config_sha256':cfg.digest()}
    if success and not a.no_spread:present_spread(ex,P)
    P.close();summary['frames']=P.frames;summary['wall_seconds']=time.perf_counter()-t0;summary['video_seconds']=P.frames/FPS
    out.with_suffix('.json').write_text(json.dumps(summary,indent=2,default=str)+'\n');print(json.dumps({k:summary[k] for k in ('success','vision_verified','peak_force_norm_N','frames','video_seconds')}))
