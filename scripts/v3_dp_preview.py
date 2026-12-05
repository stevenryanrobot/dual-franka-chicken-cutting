"""DP preview episodes (V3_DESIGN preview section): DP-state / DP-image on
P1_normal = train_overrides(40100), P2_slip = s2_overrides('slip_push', 40101).

  MUJOCO_GL=egl systemd-run --user --scope -p MemoryMax=30G .venv/bin/python \
     scripts/v3_dp_preview.py --method DPstate --ckpt <best.pt> --scenario P1_normal

Writes evidence/v3/preview/<method>_<scenario>/: result.json, timeseries.csv,
overview.mp4 (sim.render('overview') at 10 Hz, no overlay, H.264 yuv420p),
frames.json (sim time of every video frame), dp_log.json (executed actions).
"""
import argparse,csv,json,os,subprocess,sys,time
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import numpy as np
from dualcut.config import Config
from dualcut.simulation import Simulation
from dualcut.v3.scenarios import train_overrides,s2_overrides
from dualcut.v3.evaluator import evaluate,force_metrics
from dualcut.v3.dp.rollout import DPRunner

SCEN={'P1_normal':('S1','normal',lambda:train_overrides(40100)),
      'P2_slip':('S2','slip_push',lambda:s2_overrides('slip_push',40101))}

def git_commit():
    return subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--method',choices=['DPstate','DPimage'],required=True)
    ap.add_argument('--ckpt',required=True);ap.add_argument('--scenario',choices=list(SCEN),required=True)
    ap.add_argument('--out',default=str(ROOT/'evidence/v3/preview'))
    a=ap.parse_args();suite,kind,ov=SCEN[a.scenario];ov=ov()
    out=Path(a.out)/f'{a.method}_{a.scenario}';out.mkdir(parents=True,exist_ok=True)
    t0=time.perf_counter();cfg=Config.load(**ov);sim=Simulation(cfg)
    W,H=cfg.image_width,cfg.image_height;times=[]
    ff=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r','10','-i','-',
                         '-c:v','libx264','-pix_fmt','yuv420p',str(out/'overview.mp4')],stdin=subprocess.PIPE)
    def frame(s):
        ff.stdin.write(np.ascontiguousarray(s.render('overview')).tobytes());times.append(float(s.data.time))
    runner=DPRunner(sim,os.path.expanduser(a.ckpt),frame_cb=frame,seed=0)
    dp=runner.run()
    ff.stdin.close();ff.wait()
    ev=evaluate(sim,'halves');fm=force_metrics(sim.rows)
    if dp['watchdog']:success=False;failure=dp['watchdog']
    else:
        success=bool(ev['success'])
        failure=None if success else (('TIMEOUT_120s; ' if dp['ended_by']=='timeout' else 'END_FLAG; ')+
                 f"evaluator: valid_pieces={ev['valid_pieces']}/{ev['target_pieces']}, extra_strips={ev['extra_strips']}, "
                 f"broken_links={ev['broken_links_total']}, cut_position_ok={ev['cut_position_ok']}")
    res={'method':a.method,'suite':'preview','preview_scenario':a.scenario,'scenario_kind':kind,'nominal_suite':suite,'instruction_id':None,
         'seed':cfg.seed,'overrides':ov,'config_sha256':cfg.digest(),'git_commit':git_commit(),'checkpoint':os.path.expanduser(a.ckpt),
         'success':success,'eval':ev,'failure_reason':failure,'ended_by':dp['ended_by'],
         'sim_seconds':dp['sim_seconds'],'wall_seconds':time.perf_counter()-t0,
         'peak_knife_force_N':float(sim.peak_force),'peak_knife_force_note':'norm of bias-compensated right wrist force, physics rate (2 kHz)',
         'hold_force_std_N':fm.get('hold_force_std_N'),'hold_force_mean_N':fm.get('hold_force_mean_N'),'force_metrics':fm,
         'peak_hold_force_N':float(sim.peak_hold_force),'recoveries':None,'skills':None,'gpt':None,
         'dp':{'inference_hz':dp['inference_hz'],'latency_ms_mean':dp['latency_ms_mean'],'latency_ms_p95':dp['latency_ms_p95'],
               'steps':dp['policy_steps'],'inferences':dp['inferences'],'policy_rate_hz':10,'action_horizon_executed':8,
               'ik_nonconverged_ticks':dp['ik_nonconverged_ticks'],
               'inference_hz_note':'1000/latency_ms_mean (achievable inference rate, DDIM 10 steps, batch 1, RTX 4090); policy runs at 10 Hz sim time, re-planning every 8 steps'},
         'video':{'file':'overview.mp4','camera':'overview','fps':10,'frames':len(times),'overlay':False}}
    (out/'result.json').write_text(json.dumps(res,indent=1,default=float)+'\n')
    (out/'frames.json').write_text(json.dumps(times)+'\n')
    (out/'dp_log.json').write_text(json.dumps(runner.log)+'\n')
    with (out/'timeseries.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(sim.rows[0]));w.writeheader();w.writerows(sim.rows)
    sim.close()
    print(json.dumps({k:res[k] for k in ('method','preview_scenario','success','failure_reason','ended_by','sim_seconds','wall_seconds','peak_knife_force_N')}|{'dp':res['dp']},default=float))

if __name__=='__main__':main()
