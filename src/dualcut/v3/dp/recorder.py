"""Record SM (RulePlanner + SkillExecutor, rgbd vision, force control)
demonstrations for the Diffusion Policy baselines.

Same flow as dualcut.run.episode (same planner, executor, watchdog); only a
frame_callback is attached (no source changes to skills/simulation). Every
camera tick (10 Hz sim time) a frame is stored: joints, actual TCP pose+yaw,
bias-compensated wrist forces, the commanded TCP target (FK of data.ctrl),
the `top` RGB+depth (128x128), the skill/phase (analysis only).

End label: frames recorded while the final `release` skill runs, plus a 1 s
idle tail after release (commands held, nothing moves; 10 frames), get
end_flag=1. Every other frame 0.

Kept as a training demo only if the SM run ends COMPLETE *and* the unified
evaluator (dualcut.v3.evaluator.evaluate(sim,'halves')) says success.
Failed runs are recorded in the attempt log (result json) but not kept.
"""
import json,os,time,traceback,subprocess
from pathlib import Path
import numpy as np
from ...config import Config
from ...simulation import Simulation,SimulationError
from ...skills import SkillExecutor
from ... import skills as _skills_mod
import dualcut as _dualcut
from ...agent import RulePlanner,validate_choice
from ..evaluator import evaluate,force_metrics
from .common import PoseProbe,proprio,camera_image

IDLE_TAIL_S=1.0

def git_commit():
    try:return subprocess.check_output(['git','rev-parse','HEAD'],cwd=Path(__file__).resolve().parents[4],text=True).strip()
    except Exception:return None

def record_demo(overrides,out_npz,out_json,keep_failed=False):
    t0=time.perf_counter();cfg=Config.load(**overrides);sim=Simulation(cfg);probe=PoseProbe(sim)
    frames=[];executor=None;events=[];failure=None
    def grab(s):
        fr=proprio(s,probe);rgb,depth=camera_image(s)
        fr.update(t=float(s.data.time),rgb=rgb,depth=depth,
                  skill=(executor.current_skill or 'none') if executor else 'none',
                  phase=executor.phase if executor else 'idle')
        frames.append(fr)
    try:
        provider=RulePlanner(cfg.max_recoveries)
        executor=SkillExecutor(sim,'rgbd','force',grab)
        grab(sim)   # t0 frame (before the first skill)
        for _ in range(cfg.max_agent_steps):
            snap=executor.snapshot();choice=provider.choose(snap)
            validate_choice({'skill':choice},snap['allowed_skills'])
            r=executor.execute(choice);events.append(r.dump())
            if executor.state in ('COMPLETE','ABORTED'):break
        if executor.state not in ('COMPLETE','ABORTED'):failure='MAX_AGENT_STEPS'
        elif executor.state=='ABORTED':
            fails=[e['detail'] for e in events if e['status']=='FAILED'];failure='SM_ABORTED: '+(fails[-1] if fails else 'not verified')
        if executor.state=='COMPLETE':
            # idle tail: hold the last joint commands, end_flag frames
            executor.current_skill='end'
            for _ in range(round(IDLE_TAIL_S*cfg.control_hz)):executor.tick('end_idle',update_hold=False)
    except Exception as e:
        failure=f'{type(e).__name__}: {e}';(Path(out_json).with_suffix('.error.txt')).write_text(traceback.format_exc())
    ev=evaluate(sim,'halves');fm=force_metrics(sim.rows)
    success=bool(failure is None and executor is not None and executor.state=='COMPLETE' and ev['success'])
    res={'seed':cfg.seed,'overrides':overrides,'config_sha256':cfg.digest(),'git_commit':git_commit(),
         'method':'SM_demo','vision':'rgbd','controller':'force','kept':success,'success':success,
         'sm_state':executor.state if executor else None,'failure_reason':failure if not success else None,
         'eval':ev,'force_metrics':fm,'sim_seconds':float(sim.data.time),'wall_seconds':time.perf_counter()-t0,
         'n_frames':len(frames),'skills':[e['skill'] for e in events],'events':events,
         'recoveries':int(executor.recoveries) if executor else 0,
         'dualcut_file':_dualcut.__file__,'skills_file':_skills_mod.__file__}
    if success or keep_failed:
        end=np.array([1 if f['skill'] in ('release','end') else 0 for f in frames],np.uint8)
        arr={k:np.stack([f[k] for f in frames]) for k in ('q_left','q_right','tcp_left','tcp_right','f_left','f_right','cmd_left','cmd_right','rgb','depth')}
        tmp=Path(str(out_npz)+'.tmp')
        with open(tmp,'wb') as fh:
            np.savez_compressed(fh,t=np.array([f['t'] for f in frames]),end=end,
                                skill=np.array([f['skill'] for f in frames]),phase=np.array([f['phase'] for f in frames]),**arr)
            fh.flush();os.fsync(fh.fileno())
        os.replace(tmp,out_npz)
        res['npz']=str(out_npz);res['end_frames']=int(end.sum())
    # the json is written last (atomic): its existence marks the seed as done
    atomic_write_text(out_json,json.dumps(res,indent=1,default=float)+'\n')
    sim.close();return res

def atomic_write_text(path,text):
    path=Path(path);tmp=path.with_name(path.name+'.tmp')
    with open(tmp,'w') as fh:fh.write(text);fh.flush();os.fsync(fh.fileno())
    os.replace(tmp,path)
