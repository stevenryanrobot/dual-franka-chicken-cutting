"""One DP trial (validation rollout or formal trial), written atomically.

The trial directory is first written as `<dir>.tmp/` and renamed to `<dir>/`
when complete; `result.json` inside the final directory marks it done. A
leftover `.tmp` directory (crash / reboot) is deleted and the trial re-run.
Fields follow V3_DESIGN §3 (+ §8.4 posthoc when requested).
"""
import csv,gzip,hashlib,json,os,shutil,subprocess,time
from pathlib import Path
import numpy as np

def git_commit(root):
    c=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    dirty=bool(subprocess.run(['git','status','--porcelain','--untracked-files=no'],cwd=root,capture_output=True,text=True).stdout.strip())
    return c+('+dirty' if dirty else '')

def sha256(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''):h.update(b)
    return h.hexdigest()

def done(trial_dir):return (Path(trial_dir)/'result.json').exists()

def run_trial(method,ckpt,overrides,trial_dir,*,suite,scenario_kind,instruction_id=None,task='halves',
              video_path=None,posthoc=False,max_time=None,repo_root=None,extra=None,sampler_seed=0,dev=None):
    from ...config import Config
    from ...simulation import Simulation
    from ..evaluator import evaluate,force_metrics
    from .rollout import DPRunner
    trial_dir=Path(trial_dir);tmp=trial_dir.with_name(trial_dir.name+'.tmp')
    if done(trial_dir):return json.loads((trial_dir/'result.json').read_text())
    if tmp.exists():shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    t0=time.perf_counter();cfg=Config.load(**overrides);sim=Simulation(cfg)
    pre=None;ph=None
    if posthoc:
        from .. import posthoc as PH
        pre=PH.capture_pre(sim)          # before the method acts (camera only)
    times=[];ff=None;vtmp=None
    if video_path:
        video_path=Path(video_path);video_path.parent.mkdir(parents=True,exist_ok=True);vtmp=video_path.with_name(video_path.name+'.tmp.mp4')
        W,H=cfg.image_width,cfg.image_height
        ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','10','-i','-',
                             '-c:v','libx264','-pix_fmt','yuv420p',str(vtmp)],stdin=subprocess.PIPE)
    def frame(s):
        times.append(float(s.data.time))
        if ff:ff.stdin.write(np.ascontiguousarray(s.render('overview')).tobytes())
    dev=dev or os.environ.get('DUALCUT_DP_DEVICE','cuda')
    runner=DPRunner(sim,str(ckpt),dev=dev,frame_cb=frame,seed=sampler_seed)
    dp=runner.run(max_time=max_time)
    if ff:ff.stdin.close();ff.wait()
    ev=evaluate(sim,task);fm=force_metrics(sim.rows)      # oracle evaluation BEFORE any post-hoc probe
    rows_method=list(sim.rows);peak_phys=float(sim.peak_force);peak_hold_phys=float(sim.peak_hold_force)
    finite=bool(np.all(np.isfinite(sim.data.qpos)))
    if posthoc:
        if finite:
            try:ph=PH.probe_after(sim,pre,task)
            except Exception as e:ph={'status':'UNDETERMINED','vision_separated':None,'reason':f'{type(e).__name__}: {e}'}
        else:ph={'status':'UNDETERMINED','vision_separated':None,'reason':'non-finite state after the method'}
    if dp['watchdog']:success=False;failure=dp['watchdog']
    else:
        success=bool(ev['success'])
        failure=None if success else (('TIMEOUT' if dp['ended_by']=='timeout' else 'END_FLAG')+
                 f": valid_pieces={ev['valid_pieces']}/{ev['target_pieces']}, extra_strips={ev['extra_strips']}, "
                 f"broken_links={ev['broken_links_total']}, cut_position_ok={ev['cut_position_ok']}")
    root=repo_root or Path(__file__).resolve().parents[4]
    res={'method':method,'suite':suite,'scenario_kind':scenario_kind,'instruction_id':instruction_id,'task':task,
         'seed':cfg.seed,'overrides':overrides,'config_sha256':cfg.digest(),'git_commit':git_commit(root),
         'checkpoint':str(ckpt),'checkpoint_sha256':sha256(ckpt),
         'success':success,'eval':ev,'failure_reason':failure,'ended_by':dp['ended_by'],'watchdog':dp['watchdog'],
         'sim_seconds':dp['sim_seconds'],'wall_seconds':time.perf_counter()-t0,
         'peak_knife_force_N':fm.get('peak_knife_force_norm_N_100Hz'),
         'peak_knife_force_norm_N_physics':peak_phys,'peak_hold_force_norm_N':peak_hold_phys,
         'hold_force_std_N':fm.get('hold_force_std_N'),'hold_force_mean_N':fm.get('hold_force_mean_N'),'force_metrics':fm,
         'recoveries':None,'skills':None,'gpt':None,
         'dp':{'inference_hz':dp['inference_hz'],'latency_ms_mean':dp['latency_ms_mean'],'latency_ms_p95':dp['latency_ms_p95'],
               'steps':dp['policy_steps'],'inferences':dp['inferences'],'policy_rate_hz':10,'action_horizon_executed':runner.act_h,
               'ik_nonconverged_ticks':dp['ik_nonconverged_ticks'],'sampler_seed':sampler_seed,'device':dev,
               'inference_hz_note':'1000/latency_ms_mean (achievable inference rate, DDIM 10 steps, batch 1); policy runs at 10 Hz sim time'}}
    if posthoc:res['posthoc_pre']={k:v for k,v in (pre or {}).items() if k!='observation'};res['posthoc_probe']=ph
    if video_path:
        os.replace(vtmp,video_path)
        res['video']={'file':str(video_path),'sha256':sha256(video_path),'camera':'overview','fps':10,'frames':len(times),'overlay':False}
    if extra:res.update(extra)
    (tmp/'frames.json').write_text(json.dumps(times)+'\n')
    (tmp/'dp_log.json').write_text(json.dumps(runner.log)+'\n')
    with gzip.open(tmp/'timeseries.csv.gz','wt',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows_method[0]));w.writeheader();w.writerows(rows_method)
    if posthoc and len(sim.rows)>len(rows_method):
        with gzip.open(tmp/'posthoc_timeseries.csv.gz','wt',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(sim.rows[0]));w.writeheader();w.writerows(sim.rows[len(rows_method):])
    with open(tmp/'result.json','w') as f:f.write(json.dumps(res,indent=1,default=float)+'\n');f.flush();os.fsync(f.fileno())
    sim.close()
    if trial_dir.exists():shutil.rmtree(trial_dir)     # (no result.json in it: incomplete)
    os.replace(tmp,trial_dir)
    return res
