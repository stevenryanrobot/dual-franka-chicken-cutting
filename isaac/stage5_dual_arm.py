"""Stage 5: full dual-arm task in Isaac Sim with the project's own
dualcut.skills.SkillExecutor + dualcut.agent.RulePlanner (same FSM, same
admittance hold/feed controllers reading the wrist sensor, same cut logic).

  observe -> stabilize (pad closed-loop on left wrist force) -> align -> cut
  (force-admittance feed + sawing, process-zone damage) -> retract -> verify
  -> release.

Options: --vision oracle|rgbd, --video PATH (H.264 via ffmpeg from an Isaac
RTX camera, 30 fps of sim time), --dt, --seed, --tag.
Output: isaac/results/stage5_<tag>.json + timeseries csv.
"""
import argparse, csv, hashlib, subprocess, time
from pathlib import Path
from _common import start_app, write_result, provenance, log, RESULTS, ROOT
ap = argparse.ArgumentParser()
ap.add_argument('--vision', default='oracle', choices=['oracle', 'rgbd']); ap.add_argument('--video', default=None)
ap.add_argument('--dt', type=float, default=None); ap.add_argument('--seed', type=int, default=None)
ap.add_argument('--tag', default=None); ap.add_argument('--fps', type=float, default=30.)
ap.add_argument('--velocity-source', default='displacement', choices=['displacement', 'physx'])
ap.add_argument('--config', default=None); ap.add_argument('--video-camera', default='front')
args, _ = ap.parse_known_args()
app = start_app()
import numpy as np
from dualcut.config import Config
from dualcut.skills import SkillExecutor
from dualcut.agent import RulePlanner, validate_choice
from dualcut.isaac.backend import IsaacCuttingSim

cfg = Config.load(args.config, dt=args.dt, seed=args.seed)
tag = args.tag or f'{args.vision}_dt{cfg.dt:g}_seed{cfg.seed}'
res = {'stage': 5, 'tag': tag, 'vision': args.vision, 'velocity_source': args.velocity_source,
       'provenance': provenance(cfg), 'checks': {}, 'events': []}
for f in ('skills.py', 'vision.py', 'control.py', 'tissue.py', 'agent.py'):
    res['provenance'][f'sha256_{f}'] = hashlib.sha256((ROOT / 'src/dualcut' / f).read_bytes()).hexdigest()
res['provenance']['src_dirty'] = subprocess.run(['git', '-C', str(ROOT), 'status', '--short', 'src/dualcut'], capture_output=True, text=True).stdout
writer = None; sim = None; t0 = time.perf_counter(); n_frames = 0
try:
    cams = ('top',) if args.vision == 'rgbd' or args.video else ()
    sim = IsaacCuttingSim(cfg, cameras=cams, video_camera=args.video_camera if args.video else None,
                          video_size=(1280, 720), velocity_source=args.velocity_source)
    if args.video:
        from PIL import Image, ImageDraw, ImageFont
        W, H = 1280, 720
        Path(args.video).parent.mkdir(parents=True, exist_ok=True)
        writer = subprocess.Popen(['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                                   '-r', str(args.fps), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', args.video],
                                  stdin=subprocess.PIPE)
        try:
            font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 22)
        except Exception:
            font = ImageFont.load_default()
        every = max(1, round(1 / args.fps / cfg.dt)); state = {'phase': '', 'skill': ''}

        def grab(s):
            global n_frames
            if s.step_count % every:
                return
            rgb = s.render('video', warmup=1)
            im = Image.fromarray(rgb); dr = ImageDraw.Draw(im)
            fz = s.contact_force(s.right, False)[2]; hz = s.contact_force(s.left, False)[2]
            txt = (f't = {s.data.time:5.2f} s   skill: {state["skill"]}   seam links broken: {100 * s.tissue.broken_fraction:3.0f}%   '
                   f'knife Fz {fz:+.2f} N   pad Fz {hz:+.2f} N')
            dr.rectangle([0, 0, W, 36], fill=(20, 20, 20)); dr.text((12, 7), txt, fill=(240, 240, 240), font=font)
            dr.rectangle([0, H - 34, W, H], fill=(20, 20, 20))
            dr.text((12, H - 30), f'Isaac Sim 5.1.0 PhysX | 126 rigid particles + dualcut.tissue | joint-driven Pandas | vision: {args.vision}',
                    fill=(210, 210, 210), font=font)
            writer.stdin.write(np.asarray(im).tobytes()); n_frames += 1
        sim.step_hooks.append(grab)
    provider = RulePlanner(cfg.max_recoveries)
    ex = SkillExecutor(sim, args.vision, 'force', None)
    for _ in range(cfg.max_agent_steps):
        snap = ex.snapshot(); choice = provider.choose(snap)
        validate_choice({'skill': choice}, snap['allowed_skills'])
        if args.video: state['skill'] = choice
        r = ex.execute(choice)
        res['events'].append(r.dump()); log(f'{r.sim_time:6.2f}s {choice:10s} {r.status:8s} {r.detail}')
        if ex.state in ('COMPLETE', 'ABORTED'):
            break
    s = sim
    res['final_state'] = ex.state
    res['success'] = ex.state == 'COMPLETE' and s.tissue.separated
    res['broken_fraction'] = s.tissue.broken_fraction; res['separated'] = s.tissue.separated
    res['sim_seconds'] = s.data.time; res['wall_seconds'] = time.perf_counter() - t0
    res['peak_force_norm_N'] = s.peak_force; res['peak_abs_force_N'] = s.peak_abs_z; res['peak_hold_force_norm_N'] = s.peak_hold_force
    res['max_lateral_error_m'] = s.max_lateral_error
    rows = s.rows
    cut = [r for r in rows if r['phase'] == 'cut']; stab = [r for r in rows[:next((i for i, r in enumerate(rows) if r['phase'] == 'cut'), len(rows))] if r['phase'] == 'stabilize']
    res['hold_force_z_last1s_mean_N'] = float(np.mean([r['hold_force_z'] for r in stab[-100:]])) if stab else None
    res['hold_force_z_during_cut_mean_N'] = float(np.mean([r['hold_force_z'] for r in cut])) if cut else None
    res['hold_force_z_during_cut_std_N'] = float(np.std([r['hold_force_z'] for r in cut])) if cut else None
    res['knife_force_z_during_cut_p95_N'] = float(np.percentile([abs(r['force_z']) for r in cut], 95)) if cut else None
    res['observation_log_len'] = len(ex.observation_log); res['verify_log'] = getattr(ex, 'verify_log', None)
    res['verification_mode'] = getattr(ex, 'verification_mode', 'oracle_graph')
    res['video_frames'] = n_frames
    res['checks']['task_complete'] = bool(res['success'])
    res['hold_force_z_end_of_stabilize_N'] = float(stab[-1]['hold_force_z']) if stab else None
    res['checks']['hold_force_closed_loop_near_target'] = (res['hold_force_z_during_cut_mean_N'] is not None and abs(res['hold_force_z_during_cut_mean_N'] - cfg.hold_force) < .1
                                                         and abs(res['hold_force_z_end_of_stabilize_N'] - cfg.hold_force) < .25)
    res['checks']['knife_force_below_limit'] = s.peak_force < cfg.max_force and s.peak_hold_force < cfg.max_hold_force
    res['checks']['no_forbidden_contacts'] = not any('FORBIDDEN' in e['detail'] for e in res['events'])
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
finally:
    if writer:
        writer.stdin.close(); writer.wait()
try:
    rows = sim.rows
    with (RESULTS / f'stage5_{tag}.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    np.savez_compressed(RESULTS / f'stage5_{tag}_final.npz', damage=sim.tissue.damage, energy=sim.tissue.energy, nodes=sim.nodes()[0], qpos=sim.data.qpos)
except Exception:
    pass
write_result(f'stage5_{tag}', res)
app.close()
