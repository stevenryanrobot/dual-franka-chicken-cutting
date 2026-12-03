import csv,json,time,platform,importlib.metadata
from pathlib import Path
import numpy as np
from .simulation import Simulation
from .skills import SkillExecutor
from .agent import RulePlanner,GPTPlanner,validate_choice

def write_json(path,obj):
    Path(path).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n')

def episode(cfg,out,vision='oracle',controller='force',planner='rule',video=False,viewer=False):
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    write_json(out/'config.json',cfg.dump());start=time.perf_counter();events=[];failure=None;sim=None;handle=None;writer=None
    verify_log=[];recover_log=[];verification='vision_probe' if vision=='rgbd' else 'oracle_graph'
    provider=None
    def frame(sim):
        nonlocal writer
        if handle:handle.sync()
        if video:
            import cv2
            rgb=sim.render('overview')
            # Presentation overlay only. The perception camera is unmodified.
            cv2.putText(rgb,f't = {sim.data.time:.2f} s | seam links broken: {100*sim.tissue.broken_fraction:.0f}%',
                        (12,24),cv2.FONT_HERSHEY_SIMPLEX,.48,(250,250,250),1,cv2.LINE_AA)
            cv2.putText(rgb,'Synthetic tissue | graph-based evaluation',
                        (12,cfg.image_height-12),cv2.FONT_HERSHEY_SIMPLEX,.44,(40,40,40),1,cv2.LINE_AA)
            if writer is None:
                writer=cv2.VideoWriter(str(out/'episode.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),cfg.camera_hz,(cfg.image_width,cfg.image_height))
                if not writer.isOpened():raise RuntimeError('Video writer could not open MP4')
            writer.write(cv2.cvtColor(rgb,cv2.COLOR_RGB2BGR))
    try:
        provider=GPTPlanner('Cut the chicken along the visible marked seam.') if planner=='gpt' else RulePlanner(cfg.max_recoveries)
        sim=Simulation(cfg)
        if viewer:
            import mujoco.viewer
            handle=mujoco.viewer.launch_passive(sim.model,sim.data)
        executor=SkillExecutor(sim,vision,controller,frame if video or viewer else None)
        for _ in range(cfg.max_agent_steps):
            snapshot=executor.snapshot();t=time.perf_counter();choice=provider.choose(snapshot)
            decision_seconds=time.perf_counter()-t
            validate_choice({'skill':choice},snapshot['allowed_skills'])
            result=executor.execute(choice)
            events.append({'choice':choice,'decision_wall_seconds':decision_seconds,'provider':planner,'input':snapshot,**result.dump()})
            print(f"{result.sim_time:6.2f}s {choice:10s} {result.status:8s} {result.detail}",flush=True)
            if executor.state in ('COMPLETE','ABORTED'):break
        if executor.state not in ('COMPLETE','ABORTED'):failure='MAX_AGENT_STEPS'
        write_json(out/'observations.json',executor.observation_log)
        verify_log=executor.verify_log;recover_log=executor.recover_log;verification=executor.verification_mode
        success=executor.state=='COMPLETE' and sim.tissue.separated
        if executor.state=='COMPLETE' and not sim.tissue.separated and failure is None:
            failure='VERIFIED_BUT_NOT_SEPARATED: evaluator graph shows intact seam links'
        if not success and failure is None:
            failures=[e['detail'] for e in events if e['status']=='FAILED']
            failure=failures[-1] if failures else 'TASK_NOT_COMPLETED'
    except Exception as e:
        success=False;failure=f'{type(e).__name__}: {e}'
        import traceback
        (out/'error.txt').write_text(traceback.format_exc())
    finally:
        if handle:handle.close()
        if writer:writer.release()
    rows=sim.rows if sim else []
    if rows:
        with (out/'timeseries.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    forces=np.array([r['force_z'] for r in rows])
    summary={'success':bool(success),'failure':failure,'planner':planner,'controller':controller,'vision':vision,
             'verification':verification,'vision_verified':bool(verification=='vision_probe' and any(v['decision'] for v in verify_log)),'verify_log':verify_log,'recover_log':recover_log,'seed':cfg.seed,'config_sha256':cfg.digest(),
             'wall_seconds':time.perf_counter()-start,'sim_seconds':float(sim.data.time) if sim else 0.,
             'peak_abs_force_N':sim.peak_abs_z if sim else None,
             'peak_force_norm_N':sim.peak_force if sim else None,
             'peak_hold_force_norm_N':sim.peak_hold_force if sim else None,
             'max_lateral_error_m':sim.max_lateral_error if sim else None,
             'forbidden_contact_events':sim.contact_faults if sim else 0,
             'peak_sample_rate_hz':1/cfg.dt,'force_percentile_sample_rate_hz':cfg.control_hz,
             'force_p95_N':float(np.percentile(np.abs(forces),95)) if len(forces) else None,
             'broken_fraction':sim.tissue.broken_fraction if sim else 0.,
             'events':events,'python':platform.python_version(),
             'mujoco':importlib.metadata.version('mujoco'),
             'material_model':'synthetic_mass_spring_predefined_seam','api_trace':getattr(provider,'trace',[])}
    summary['api_status']='BLOCKED' if failure and ('is missing' in failure or 'Set OPENAI_MODEL' in failure) else ('EXECUTED' if planner=='gpt' and getattr(provider,'trace',[]) else 'NOT_EXECUTED')
    if sim:
        np.savez_compressed(out/'final_state.npz',qpos=sim.data.qpos,qvel=sim.data.qvel,damage=sim.tissue.damage,fracture_energy=sim.tissue.energy)
        if video or vision=='rgbd':
            try:
                from PIL import Image
                Image.fromarray(sim.render('overview')).save(out/'final.png')
            except Exception as e:summary['final_image_error']=str(e)
        sim.close()
    write_json(out/'summary.json',summary)
    return summary

def report(root):
    root=Path(root);runs=[json.loads(f.read_text()) for f in sorted(root.rglob('summary.json'))];groups={}
    for r in runs:groups.setdefault((r['planner'],r['controller'],r['vision']),[]).append(r)
    tm={json.loads(f.read_text()).get('tissue_model','box') for f in sorted(root.rglob('config.json'))}
    hdr=('Synthetic tet-link chicken-breast model (path A, parameters not calibrated); no predefined cut plane: fracture only where the blade sweeps.'
         if tm=={'fillet'} else 'Synthetic tissue; predefined seam.')
    lines=['# Experiment report','',hdr+' See per-run verification mode.','',
           '| Planner | Controller | Vision | Trials | Successes | Success rate | Mean peak absolute Fz (N) |',
           '|---|---|---|---:|---:|---:|---:|']
    for key,rs in groups.items():
        peaks=[r['peak_abs_force_N'] for r in rs if r['peak_abs_force_N'] is not None]
        lines.append('| '+' | '.join(key)+f" | {len(rs)} | {sum(r['success'] for r in rs)} | {np.mean([r['success'] for r in rs]):.1%} | {np.mean(peaks) if peaks else float('nan'):.2f} |")
    lines+=['','## Failed trials','']+[f"- seed {r['seed']}, {r['planner']}/{r['controller']}/{r['vision']}: {r['failure']}" for r in runs if not r['success']]
    acceptance=root/'ACCEPTANCE.json'
    if acceptance.exists():
        a=json.loads(acceptance.read_text());lines+=['','## Acceptance gates','',f"Overall acceptance: {'PASS' if a['passed'] else 'NOT PASSED'}"]
        lines += [f'- Failed gate: {name}' for name,passed in a['checks'].items() if not passed]
    (root/'REPORT.md').write_text('\n'.join(lines)+'\n')
    return {'trials':len(runs),'successes':sum(r['success'] for r in runs)}
