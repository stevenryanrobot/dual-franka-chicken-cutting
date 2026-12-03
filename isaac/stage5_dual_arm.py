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
ap.add_argument('--config', default=None); ap.add_argument('--video-camera', default='showcase'); ap.add_argument('--spread', action='store_true')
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
    vnames = args.video_camera.split(','); VSIZE = (1280 // len(vnames), 720)
    sim = IsaacCuttingSim(cfg, cameras=cams, video_camera=args.video_camera if args.video else None,
                          video_size=VSIZE, velocity_source=args.velocity_source)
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
        every = max(1, round(1 / args.fps / cfg.dt)); state = {'phase': '', 'skill': '', 'banner': ''}
        small = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 16) if hasattr(font, 'path') else font
        hist = []  # (t, knife |F|, knife Fz, pad |F|)

        def curve(dr, x0, y0, w, h):
            """Live force-vs-time inset (wrist sensor after bias removal)."""
            dr.rectangle([x0, y0, x0 + w, y0 + h], fill=(28, 28, 28), outline=(90, 90, 90))
            a = np.array(hist); T = max(30., a[-1, 0] * 1.05); fmax = 4.
            X = lambda t: x0 + 40 + (w - 50) * t / T; Y = lambda f: y0 + h - 22 - (h - 40) * np.clip(f, 0, fmax) / fmax
            for f in range(0, 5):
                dr.line([X(0), Y(f), X(T), Y(f)], fill=(55, 55, 55)); dr.text((x0 + 6, Y(f) - 9), f'{f} N', fill=(150, 150, 150), font=small)
            for col, k, lab, ly in (((255, 120, 90), 1, 'knife |F|', 6), ((255, 210, 120), 2, 'knife Fz', 24), ((90, 180, 255), 3, 'pad |F|', 42)):
                pts = [(X(r[0]), Y(r[k])) for r in a[::max(1, len(a) // 600)]]
                if len(pts) > 1: dr.line(pts, fill=col, width=2)
                dr.text((x0 + w - 110, y0 + ly), lab, fill=col, font=small)
            dr.text((x0 + 44, y0 + h - 20), f'0 .. {T:.0f} s sim time   (wrist F/T, bias removed)', fill=(150, 150, 150), font=small)

        def grab(s):
            global n_frames
            if s.step_count % every:
                return
            rgb = s.render('video') if len(vnames) == 1 else np.concatenate([s.render(f'video{k}') for k in range(len(vnames))], axis=1)
            im = Image.fromarray(rgb); dr = ImageDraw.Draw(im)
            fk = s.contact_force(s.right, False); fp = s.contact_force(s.left, False)
            hist.append((s.data.time, float(np.linalg.norm(fk)), float(fk[2]), float(np.linalg.norm(fp))))
            skill = state['skill'] if state['skill'] == 'spread' else ((getattr(globals().get('ex'), 'current_skill', None) or state['skill']) if 'ex' in globals() else state['skill'])
            txt = (f't={s.data.time:5.2f}s  skill: {skill:<9s} broken {100 * s.tissue.broken_fraction:3.0f}%  '
                   f'knife |F| {np.linalg.norm(fk):4.2f} N (Fz {fk[2]:+.2f})  pad |F| {np.linalg.norm(fp):4.2f} N')
            dr.rectangle([0, 0, W, 36], fill=(20, 20, 20)); dr.text((12, 7), txt, fill=(240, 240, 240), font=font)
            if state['banner']:
                dr.rectangle([0, 36, W, 66], fill=(120, 60, 0)); dr.text((12, 40), state['banner'], fill=(255, 240, 220), font=font)
            curve(dr, W - 430, H - 34 - 190, 420, 180)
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
    res['force_bias_world_N'] = {k: np.asarray(v).tolist() for k, v in s.force_bias.items()}; res['torque_bias_world_Nm'] = {k: np.asarray(v).tolist() for k, v in s.torque_bias.items()}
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
    if args.spread and ex.state == 'COMPLETE' and s.tissue.separated:
        # Presentation-only step AFTER COMPLETE (same as scripts/make_video.py
        # present_spread): support arm presses its half again and pulls it
        # 30 mm away.  Real dynamics; not part of the task or its success.
        from dualcut.skills import seam_frame
        from dualcut.vision import observe as _observe
        if args.video: state['banner'] = 'presentation only (after COMPLETE): pad drags its half sideways (pad target 30 mm)'
        state['skill'] = 'spread'
        ex.observation = _observe(s, args.vision); ex.do_stabilize()
        _, n_, _ = seam_frame(ex.observation); base = ex.hold_ref[:2].copy(); m = round(3. / ex.dt)
        for j in range(m): ex.hold_ref[:2] = base - .03 * min(1., (j + 1) / (.8 * m)) * n_; ex.tick('presentation_spread')
        for _ in range(round(1. / ex.dt)): ex.tick('presentation_spread')
        pn, _ = s.nodes(); T_ = s.tissue
        s0 = [i for k, i in T_.index.items() if k[0] == 0]; s1 = [i for k, i in T_.index.items() if k[0] == 1]
        top = [i for k, i in T_.index.items() if k[-1] == cfg.nz - 1]; s0t = [i for i in s0 if i in top]; s1t = [i for i in s1 if i in top]
        res['spread_peak_top_gap_m'] = float(min(pn[s1t, 1].min() - pn[s0t, 1].max(), 9))  # facing top-row gap, pad still down
        res['spread_peak_bottom_gap_m'] = float(pn[[i for i in s1 if i not in top], 1].min() - pn[[i for i in s0 if i not in top], 1].max())
        ex.holding = False; p_, _ = s.left.pose(); ex.move(s.left, [p_[0], p_[1], p_[2] + .06], duration=2.)
        for _ in range(round(1. / ex.dt)): ex.tick('presentation_hold')
        pn, _ = s.nodes(); T_ = s.tissue
        side0 = [i for k, i in T_.index.items() if k[0] == 0]; side1 = [i for k, i in T_.index.items() if k[0] == 1]
        res['spread_gap_between_half_centroids_y_m'] = float(pn[side1, 1].mean() - pn[side0, 1].mean())
        res['spread_sim_end_s'] = s.data.time; res['spread_note'] = 'presentation-only, after COMPLETE; not part of success criteria'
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
