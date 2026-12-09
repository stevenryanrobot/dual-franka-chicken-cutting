"""v3 skill-level episode (SM = RulePlanner, AG = GPTPlannerV3) with the unified
v3 outputs (docs/V3_DESIGN.md §3 and preview conventions).

Separate from dualcut.run.episode (whose v1/v2 behaviour is unchanged):
vision = rgbd, controller = force, config from dualcut.v3.scenarios overrides,
overview.mp4 (sim.render('overview') at the camera rate, no overlay, H.264) +
frames.json (sim time of every frame), evaluation by the method-independent
dualcut.v3.evaluator after the method has finished.

Task time = sim time + GPT waiting time (the simulation is paused at skill
boundaries while the planner decides; GPT latency is reported separately).
"""
import csv,gzip,hashlib,json,subprocess,time
from pathlib import Path
import numpy as np
from ..config import Config
from ..simulation import Simulation
from ..skills import SkillExecutor
from ..agent import RulePlanner,validate_choice
from .evaluator import evaluate,force_metrics
from .agentic import GPTPlannerV3,PlannerFailure,GOAL_HALVES,INSTRUCTIONS,TOOL
from .gemini_agentic import GeminiPlannerV3

REPO=Path(__file__).resolve().parents[3]
METHOD={'rule':'SM','gpt':'AG','gemini':'AG_GEMINI'}

def _json(path,obj):Path(path).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False,default=_conv)+'\n')
def _conv(o):
    if isinstance(o,np.generic):return o.item()
    if isinstance(o,np.ndarray):return o.tolist()
    raise TypeError(type(o))

def git_commit():
    try:
        h=subprocess.run(['git','rev-parse','HEAD'],cwd=REPO,capture_output=True,text=True).stdout.strip()
        dirty=subprocess.run(['git','status','--porcelain','--untracked-files=no'],cwd=REPO,capture_output=True,text=True).stdout.strip()
        return h+('+dirty' if dirty else '')
    except Exception:return None

class H264Writer:
    """Raw RGB frames piped to ffmpeg (libx264, yuv420p). No overlay."""
    def __init__(self,path,w,h,fps):
        self.p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-r',str(fps),
                                 '-i','-','-c:v','libx264','-pix_fmt','yuv420p','-crf','20',str(path)],stdin=subprocess.PIPE)
    def write(self,rgb):self.p.stdin.write(np.ascontiguousarray(rgb,dtype=np.uint8).tobytes())
    def close(self):
        self.p.stdin.close();rc=self.p.wait()
        if rc:raise RuntimeError(f'ffmpeg exited {rc}')

def run_skill_episode(overrides,out,planner='rule',suite='preview',scenario_kind='',instruction_id='halves',
                      goal=GOAL_HALVES,video=True,gpt_tag='',posthoc=False,video_path=None,ts_gzip=False,extra=None):
    """posthoc: evaluator-side capture_pre before the method acts and probe_after
    once the oracle is evaluated (dualcut.v3.posthoc, cut_w3). video_path: write
    overview.mp4 there (outside git) and record its sha256. ts_gzip: timeseries.csv.gz."""
    out=Path(out);out.mkdir(parents=True,exist_ok=True);t0=time.perf_counter()
    cfg=Config.load(**overrides);_json(out/'config.json',cfg.dump())
    sim=Simulation(cfg);frames=[];writer=None;provider=None;failure=None;events=[];last_result=None;error=None
    vpath=Path(video_path) if video_path else out/'overview.mp4'
    if video:vpath.parent.mkdir(parents=True,exist_ok=True);writer=H264Writer(vpath,cfg.image_width,cfg.image_height,cfg.camera_hz)
    pre=None
    if posthoc:
        from . import posthoc as ph
        pre=ph.capture_pre(sim)
    def frame(s):
        writer.write(s.render('overview'));frames.append(float(s.data.time))
    try:
        if writer:frame(sim)
        executor=SkillExecutor(sim,'rgbd','force',frame if writer else None)
        provider=(GPTPlannerV3(goal,tag=gpt_tag or f'{suite}/{out.name}') if planner=='gpt'
                  else GeminiPlannerV3(goal,tag=gpt_tag or f'{suite}/{out.name}') if planner=='gemini'
                  else RulePlanner(cfg.max_recoveries))
        if hasattr(provider,'attach'):provider.attach(executor)     # v4: read access for the r2 prompt variant only
        for _ in range(cfg.max_agent_steps):
            snap=executor.snapshot();st=float(sim.data.time);t=time.perf_counter()
            cp=None
            if planner in ('gpt','gemini'):
                choice=provider.choose(snap,sim_time=st,last_result=last_result);cp=(provider.last_choice or {}).get('cut_position')
            else:choice=provider.choose(snap)
            dec=time.perf_counter()-t
            validate_choice({'skill':choice,'cut_position':cp},snap['allowed_skills'])
            r=executor.execute(choice) if cp is None else executor.execute(choice,cut_position=cp);last_result=r.dump()
            ev={'skill':choice,'cut_position':cp,'sim_time_start':st,'decision_wall_s':dec,**{k:v for k,v in last_result.items() if k!='skill'}}
            if planner in ('gpt','gemini'):
                d=[x for x in provider.trace if x['kind']=='decision'][-1];ev['reason']=d['reason'];ev['response_id']=d['response_id']
            events.append(ev)
            print(f"{r.sim_time:6.2f}s {choice:10s}{'' if cp is None else f'({cp:.3f})'} {r.status:8s} {r.detail}",flush=True)
            if executor.state in ('COMPLETE','ABORTED'):break
        else:
            failure='MAX_AGENT_STEPS'
        final_state=executor.state
        if failure is None and final_state!='COMPLETE':
            fault=executor.fault or next((e['detail'].split(':')[0] for e in reversed(events) if e['status']=='FAILED'),None)
            failure=fault or ('RELEASED_UNVERIFIED' if events and events[-1]['skill']=='release' else 'METHOD_ABORTED')
    except PlannerFailure as e:
        failure=e.reason;error=str(e);final_state=getattr(locals().get('executor'),'state',None)
    except Exception as e:
        import traceback
        failure=f'{type(e).__name__}';error=str(e);final_state=getattr(locals().get('executor'),'state',None)
        (out/'error.txt').write_text(traceback.format_exc())
    finally:
        if writer:
            try:writer.close()
            except Exception as e:error=(error or '')+f' | video: {e}'
    ev_=evaluate(sim,instruction_id);fm=force_metrics(sim.rows)
    success=bool(ev_['success'] and failure is None)
    if failure is None and not ev_['success']:failure='EVAL_FAILED_AFTER_METHOD_COMPLETE'
    sim_s=float(sim.data.time);wall=time.perf_counter()-t0
    if sim.rows:
        with (gzip.open(out/'timeseries.csv.gz','wt',newline='') if ts_gzip else (out/'timeseries.csv').open('w',newline='')) as f:
            w=csv.DictWriter(f,fieldnames=list(sim.rows[0]));w.writeheader();w.writerows(sim.rows)
    if writer:_json(out/'frames.json',{'fps':cfg.camera_hz,'camera':'overview','sim_time_s':frames})
    executor=locals().get('executor')
    res={'method':METHOD[planner],'planner':planner,'suite':suite,'scenario_kind':scenario_kind,'instruction_id':instruction_id,
         'goal':goal,'seed':cfg.seed,'overrides':overrides,'config_sha256':cfg.digest(),'git_commit':git_commit(),
         'vision':'rgbd','controller':'force','success':success,'eval':ev_,'failure_reason':failure,'error':error,
         'method_final_state':final_state,'method_verified':bool(getattr(executor,'verified',False)),
         'verify_log':getattr(executor,'verify_log',[]),'recover_log':getattr(executor,'recover_log',[]),
         'sim_seconds':sim_s,'wall_seconds':wall,'peak_knife_force_N':fm.get('peak_knife_force_norm_N_100Hz'),
         'peak_knife_force_norm_N_physics':float(sim.peak_force),'peak_hold_force_norm_N':float(sim.peak_hold_force),
         'hold_force_std_N':fm.get('hold_force_std_N'),'hold_force_mean_N':fm.get('hold_force_mean_N'),'force_metrics':fm,
         'recoveries':int(getattr(executor,'recoveries',0)),'skills':events,
         'cuts_log':getattr(executor,'cuts_log',[]),'cuts_started':int(getattr(executor,'cut_index',0))+1 if executor is not None else None,
         'video':{'file':str(vpath) if video_path else 'overview.mp4','frames':len(frames),'fps':cfg.camera_hz,'overlay':False,
                  'sha256':hashlib.sha256(vpath.read_bytes()).hexdigest() if vpath.exists() else None} if writer else None,
         **(extra or {})}
    if posthoc:
        # oracle (ev_) is already evaluated and stored above; the probe restores sim.rows / peak bookkeeping
        res['posthoc_pre']=pre
        try:res['posthoc_probe']=ph.probe_after(sim,pre,instruction_id)
        except Exception as e:res['posthoc_probe']={'status':'UNDETERMINED','vision_separated':None,'reason':f'runner: {type(e).__name__}: {e}'}
    if planner in ('gpt','gemini') and isinstance(provider,(GPTPlannerV3,GeminiPlannerV3)):
        g=provider.summary(sim_s);res['gpt']=g;res['task_seconds']=sim_s+g['latency_s_total']
        _json(out/'gpt_trace.json',{'model':provider.model,'goal':goal,'instructions_sha256':hashlib.sha256(getattr(provider,'instructions',INSTRUCTIONS).encode()).hexdigest(),'instructions':getattr(provider,'instructions',INSTRUCTIONS),'tool':getattr(provider,'tool',TOOL),
                                    'calls':provider.trace,'summary':g})
    elif planner in ('gpt','gemini'):
        res['gpt']={'calls':0,'model':None,'note':'planner could not be constructed'}
    else:res['task_seconds']=sim_s
    _json(out/'result.json',res);sim.close()
    return res
