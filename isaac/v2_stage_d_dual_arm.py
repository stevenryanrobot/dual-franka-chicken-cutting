"""v2 stage d: full dual-arm task in Isaac Sim (knife_6 + press plate +
FilletTissue chicken breast) with the project's own SkillExecutor +
RulePlanner (same FSM, same admittance hold/feed reading the wrist sensors,
same cut logic, same markerless vision / vision_probe in rgbd mode).

  observe -> stabilize -> align -> cut -> retract -> verify -> release

Options: --vision oracle|rgbd, --dt, --seed, --tag, --config,
--video PATH (1280x720 H.264, 25 fps = real time of sim: oblique overview +
knife close-up from Isaac RTX cameras, perception RGB inset (the last frame
the robot used), live wrist |F| chart), --spread (presentation-only pull of
the pad's half AFTER COMPLETE, clearly labelled; not part of success).
Output: isaac/results/v2_d_<tag>.json + .csv (+ _final.npz)"""
import argparse, csv, json, subprocess, time
from pathlib import Path
from _common import start_app, write_result, provenance, log, RESULTS, ROOT
ap = argparse.ArgumentParser()
ap.add_argument('--vision', default='oracle', choices=['oracle', 'rgbd']); ap.add_argument('--video', default=None)
ap.add_argument('--dt', type=float, default=None); ap.add_argument('--seed', type=int, default=None)
ap.add_argument('--tag', default=None); ap.add_argument('--config', default=None); ap.add_argument('--spread', action='store_true')
ap.add_argument('--fps', type=int, default=25); ap.add_argument('--video-warmup', type=int, default=4)
ap.add_argument('--velocity-source', default='displacement', choices=['displacement', 'physx'])
args, _ = ap.parse_known_args()
app = start_app()
import hashlib
import numpy as np
import cv2
from v2_common import v2_config, DamageAudit, episode_metrics
from dualcut.skills import SkillExecutor, seam_frame
from dualcut.agent import RulePlanner, validate_choice
from dualcut.vision import observe
from dualcut.isaac.backend_v2 import IsaacV2Sim

cfg = v2_config(args.config, dt=args.dt, seed=args.seed)
tag = args.tag or f'{args.vision}_dt{cfg.dt:g}_seed{cfg.seed}'
res = {'stage': 'v2_d_dual_arm', 'tag': tag, 'vision': args.vision, 'velocity_source': args.velocity_source,
       'provenance': provenance(cfg), 'checks': {}, 'events': []}
for f in ('skills.py', 'vision.py', 'control.py', 'fillet_tissue.py', 'agent.py', 'tools.py', 'meatrender.py', 'scene.py'):
    res['provenance'][f'sha256_{f}'] = hashlib.sha256((ROOT / 'src/dualcut' / f).read_bytes()).hexdigest()
res['provenance']['src_dirty'] = subprocess.run(['git', '-C', str(ROOT), 'status', '--short', 'src/dualcut'], capture_output=True, text=True).stdout
W, H = 1280, 720


class Presenter:
    """Two Isaac RTX views + perception inset + live force chart (overlay
    only; the perception camera and the controller are untouched)."""
    def __init__(self, sim, ex, out, title, note):
        self.sim = sim; self.ex = ex; self.title = title; self.note = note; self.banner = None
        self.hist = []; self.frames = 0; self.render_s = 0.
        self.ff = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(args.fps),
                                    '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '19', '-movflags', '+faststart', str(out)],
                                   stdin=subprocess.PIPE)

    def frame(self, s):
        t0 = time.perf_counter()
        over, close = s.render_many(['v2_over', 'v2_close'], warmup=args.video_warmup)
        self.render_s += time.perf_counter() - t0
        canvas = np.full((H, W, 3), 18, np.uint8); canvas[:400, :640] = over; canvas[:400, 640:] = close
        per = getattr(s, 'last_perception_rgb', None)
        if per is not None:
            canvas[408:648, 8:328] = cv2.resize(per, (320, 240), interpolation=cv2.INTER_AREA)
        kf = s.contact_force(s.right, False); hf = s.contact_force(s.left, False); t = float(s.data.time)
        kn = float(np.linalg.norm(kf)); hn = float(np.linalg.norm(hf))
        self.hist.append((t, kn, hn, s.tissue.broken_fraction))
        put = lambda txt, xy, sc=.5, col=(235, 235, 235), th=1: cv2.putText(canvas, txt, xy, cv2.FONT_HERSHEY_SIMPLEX, sc, col, th, cv2.LINE_AA)
        put(self.title, (10, 22), .6, (255, 255, 255), 2)
        put(f't = {t:6.2f} s   skill: {self.ex.current_skill or "-"}   phase: {self.ex.phase}', (10, 46), .55)
        put(f'knife wrist |F| {kn:.2f} N (Fz {kf[2]:+.2f}, bias removed)   pad wrist |F| {hn:.2f} N', (10, 68), .55)
        put(f'[evaluator only] cut progress {100 * s.tissue.broken_fraction:.0f}%  separated: {s.tissue.separated}', (10, 90), .5, (255, 215, 120))
        put('oblique overview', (540, 392), .45, (230, 230, 230)); put('close-up: knife entering the meat', (650, 22), .55, (255, 255, 255), 1)
        put('perception camera RGB (last frame used by the robot)' if per is not None else 'perception: oracle (node positions, dev mode)', (10, 664), .42)
        if self.banner:
            put(self.banner, (10, 372), .55, (120, 255, 160), 2)
        put(self.note, (10, 704), .42, (200, 200, 200))
        self.chart(canvas[408:690, 340:1272])
        self.ff.stdin.write(canvas.tobytes()); self.frames += 1

    def chart(self, img):
        h, w = img.shape[:2]; img[:] = 28; a = np.array(self.hist); T = max(30., a[-1, 0] * 1.08); fmax = max(4., float(np.ceil(a[:, 1:3].max())))
        X = lambda t: (t / T * (w - 60) + 50).astype(int); Y = lambda f: (h - 20 - (f / fmax) * (h - 40)).astype(int)
        for f in range(int(fmax) + 1):
            y = int(Y(np.array(f))); cv2.line(img, (50, y), (w - 10, y), (60, 60, 60), 1)
            cv2.putText(img, f'{f} N', (5, y + 4), cv2.FONT_HERSHEY_SIMPLEX, .4, (180, 180, 180), 1)
        for tt in range(0, int(T) + 1, 5):
            x = int(X(np.array(tt))); cv2.putText(img, f'{tt}s', (x - 8, h - 5), cv2.FONT_HERSHEY_SIMPLEX, .35, (160, 160, 160), 1)
        x = X(a[:, 0])
        for col, yv, lab, ly in (((255, 120, 90), Y(np.clip(a[:, 1], 0, fmax)), 'knife wrist |F| (N, bias removed)', 14),
                                 ((90, 180, 255), Y(np.clip(a[:, 2], 0, fmax)), 'pad wrist |F| (N, bias removed)', 30),
                                 ((255, 215, 120), Y(a[:, 3] * fmax), 'cut progress (evaluator, full scale = 100 %)', 46)):
            cv2.polylines(img, [np.c_[x, yv].astype(np.int32)], False, col, 2, cv2.LINE_AA)
            cv2.putText(img, lab, (w - 380, ly), cv2.FONT_HERSHEY_SIMPLEX, .45, col, 1, cv2.LINE_AA)

    def close(self):
        self.ff.stdin.close(); self.ff.wait()


def halves_gap(sim, n):
    """Gap along the seam normal n between the two largest unbroken-link
    components (evaluator only): min over the +n half minus max over the -n half
    of node positions projected on n (nodes within 3 cm of the cut centre)."""
    T = sim.tissue; p, _ = sim.nodes(); k, lab, frac = T.components()
    big = np.argsort(-frac)[:2]
    if len(big) < 2 or frac[big[1]] < cfg.fl_sep_mass_fraction:
        return None
    u = p[:, :2] @ n; c = [u[lab == b].mean() for b in big]
    lo, hi = (big[0], big[1]) if c[0] < c[1] else (big[1], big[0])
    return {'gap_min_m': float(u[lab == hi].min() - u[lab == lo].max()), 'centroid_sep_m': float(abs(c[1] - c[0])),
            'top_gap_m': float(np.percentile(u[(lab == hi) & (p[:, 2] > np.percentile(p[:, 2], 70))], 5) - np.percentile(u[(lab == lo) & (p[:, 2] > np.percentile(p[:, 2], 70))], 95))}


def meat_check(sim):
    """Cut-aware render mesh integrity, read back from the USD prims:
    every skin/cut triangle must be driven only by nodes of ONE connected
    component of the unbroken-link graph (no triangle bridges the cut), and
    the USD arrays must equal the MeatRenderer output for the current state."""
    sim.update_meat()
    T = sim.tissue; _, lab, frac = T.components(); mr = sim.meat.mr; g = mr.last
    out = {'components': int(len(frac)), 'big_components': int(np.sum(frac >= cfg.fl_sep_mass_fraction))}
    p, _ = sim.nodes()
    for key, Wm in (('skin', mr.skin_W), ('cut', mr.cut_W)):
        mesh, _ = sim.meat.mesh[key]
        P = np.array(mesh.GetPointsAttr().Get() or [], float); F = np.array(mesh.GetFaceVertexIndicesAttr().Get() or [], int).reshape(-1, 3)
        Wc = Wm.tocsr(); bad = 0; nf = len(F)
        vcomp = []
        for i in range(Wc.shape[0]):
            cols = Wc.indices[Wc.indptr[i]:Wc.indptr[i + 1]][np.abs(Wc.data[Wc.indptr[i]:Wc.indptr[i + 1]]) > 1e-9]
            vcomp.append(set(lab[cols].tolist()))
        for f in F:
            if len(set().union(*(vcomp[v] for v in f))) > 1:
                bad += 1
        e = np.linalg.norm(P[F] - P[np.roll(F, 1, axis=1)], axis=2) if nf else np.zeros((0, 3))
        out[key] = {'faces': nf, 'faces_bridging_components': bad, 'max_edge_m': float(e.max()) if nf else 0.,
                    'usd_equals_meatrender_max_abs_m': float(np.abs(P - g[key + '_v']).max()) if nf else 0.}
    out['pass'] = out['skin']['faces_bridging_components'] == 0 and out['cut']['faces_bridging_components'] == 0 \
        and out['skin']['usd_equals_meatrender_max_abs_m'] < 1e-6
    return out


sim = None; P = None; t0 = time.perf_counter()
try:
    sim = IsaacV2Sim(cfg, cameras=('top',) if (args.vision == 'rgbd' or args.video) else (),
                     video_cameras=('v2_over', 'v2_close') if args.video else (), video_size=(640, 400), velocity_source=args.velocity_source)
    # perception inset for the video = last RGB frame the vision code requested
    _render = sim.render
    def render_keep(camera='top', depth=False, warmup=None):
        img = _render(camera, depth, warmup)
        if camera == 'top' and not depth:
            sim.last_perception_rgb = img
        return img
    sim.render = render_keep
    audit = DamageAudit(sim); sim.step_hooks.append(audit)
    ex = SkillExecutor(sim, args.vision, 'force', frame_every=max(1, round(cfg.control_hz / args.fps)))
    if args.video:
        Path(args.video).parent.mkdir(parents=True, exist_ok=True)
        title = 'Isaac Sim: knife_6 + chicken breast, ' + ('RGB-D cut line + wrist force feedback' if args.vision == 'rgbd' else 'oracle cut line + wrist force feedback')
        note = 'Isaac Sim 5.1.0 PhysX real dynamics | 334 rigid particles + dualcut FilletTissue (synthetic params) | knife_6 CC BY 4.0'
        P = Presenter(sim, ex, args.video, title, note); ex.callback = P.frame
    planner = RulePlanner(cfg.max_recoveries)
    for _ in range(cfg.max_agent_steps):
        snap = ex.snapshot(); choice = planner.choose(snap); validate_choice({'skill': choice}, snap['allowed_skills'])
        r = ex.execute(choice); res['events'].append(r.dump()); log(f'{r.sim_time:6.2f}s {choice:10s} {r.status:8s} {r.detail}')
        if P:
            if r.status == 'FAILED': P.banner = f'FAULT: {r.detail[:70]}'
            elif choice == 'verify': P.banner = (('VISION: ' if args.vision == 'rgbd' else 'ORACLE: ') + r.detail.split('->')[-1].strip())[:80]
        if ex.state in ('COMPLETE', 'ABORTED'):
            break
    s = sim; T = s.tissue
    res['final_state'] = ex.state
    res['success'] = ex.state == 'COMPLETE' and T.separated
    res['separated'] = T.separated; res['broken_fraction'] = T.broken_fraction
    res['components_mass_fraction'] = sorted(T.components()[2].tolist(), reverse=True)[:4]
    res['sim_seconds'] = float(s.data.time); res['wall_seconds'] = time.perf_counter() - t0
    res['peak_force_norm_N'] = s.peak_force; res['peak_abs_force_N'] = s.peak_abs_z; res['peak_hold_force_norm_N'] = s.peak_hold_force
    res['max_lateral_error_m'] = s.max_lateral_error; res['forbidden_contact_events'] = s.contact_faults
    res['force_bias_world_N'] = dict(s.force_bias); res['torque_bias_world_Nm'] = dict(s.torque_bias)
    res['verify_log'] = ex.verify_log; res['verification_mode'] = ex.verification_mode
    res['vision_verified'] = any(v['decision'] for v in ex.verify_log if v['mode'] == 'vision_probe')
    res['observation_log_len'] = len(ex.observation_log)
    res['metrics'] = episode_metrics(s.rows, cfg)
    res['damage_audit'] = da = audit.summary(T.critical_energy)
    res['checks']['task_complete_and_separated'] = bool(res['success'])
    res['checks']['damage_only_from_fracture_work'] = da['energy_equals_logged_work_max_abs_err_J'] < 1e-12 and da['damage_steps_with_cut_disabled'] == 0
    res['checks']['damage_only_with_knife_material_relative_motion'] = da['damage_steps_with_rel_speed_lt_1e-4'] == 0
    res['checks']['forces_below_limits'] = s.peak_force < cfg.max_force and s.peak_hold_force < cfg.max_hold_force
    res['checks']['no_forbidden_contacts'] = s.contact_faults == 0
    m = res['metrics']
    res['checks']['pad_force_closed_loop_near_target'] = m.get('pad_force_z_cut_mean_N') is not None and abs(m['pad_force_z_cut_mean_N'] - cfg.hold_force) < .15
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
    if args.spread and res['success']:
        # Presentation-only step AFTER COMPLETE (as scripts/make_video_v2.py
        # present_spread): the support arm presses its half again and pulls
        # it 30 mm away.  Real dynamics; not part of the task or its success.
        n0 = np.array(seam_frame(ex.observation)[1])
        res['spread'] = {'before': halves_gap(s, n0), 'note': 'presentation only, after COMPLETE; not part of success'}
        if P: P.banner = 'presentation only (after COMPLETE): support arm pulls its half 30 mm away'
        ex.current_skill = 'present'
        ex.observation = observe(s, args.vision); ex.do_stabilize()
        _, n, _ = seam_frame(ex.observation); base = ex.hold_ref[:2].copy(); mm = round(3. / ex.dt)
        for j in range(mm):
            ex.hold_ref[:2] = base - .03 * min(1., (j + 1) / (.8 * mm)) * n; ex.tick('presentation_spread')
        for _ in range(round(1. / ex.dt)):
            ex.tick('presentation_spread')
        res['spread']['pad_down_pulled'] = halves_gap(s, n)
        ex.holding = False; p_, _ = s.left.pose(); ex.move(s.left, [p_[0], p_[1], p_[2] + .06], duration=2.)
        for _ in range(round(1.5 / ex.dt)):
            ex.tick('presentation_hold')
        res['spread']['after_release'] = halves_gap(s, n); res['spread']['sim_end_s'] = float(s.data.time)
    if sim.meat is not None:
        res['meat_mesh_check'] = meat_check(sim)
        from PIL import Image
        for n in ('v2_over', 'v2_close'):
            if n in sim.cameras:
                Image.fromarray(sim.render(n, warmup=12)).save(RESULTS / f'v2_d_{tag}_end_{n}.png')
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
finally:
    if P:
        P.close(); res['video'] = {'path': args.video, 'frames': P.frames, 'seconds': P.frames / args.fps, 'render_wall_s': P.render_s}
try:
    with (RESULTS / f'v2_d_{tag}.csv').open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(sim.rows[0])); w.writeheader(); w.writerows(sim.rows)
    np.savez_compressed(RESULTS / f'v2_d_{tag}_final.npz', damage=sim.tissue.damage, energy=sim.tissue.energy, nodes=sim.nodes()[0], qpos=sim.data.qpos)
    res['meat_render'] = {'updates': sim.meat.updates, 'topology_updates': sim.meat.topology_updates, **sim.meat.mr.stats} if sim.meat else None
except Exception:
    pass
write_result(f'v2_d_{tag}', res)
app.close()
