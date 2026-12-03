"""Stage 6: RGB-D coordinate error, marker occlusion, safety stops (Isaac).

RGB-D: Isaac RTX camera 'top' (same pose/fovy as MuJoCo 'top'), rgb +
distance_to_image_plane depth, through the unchanged dualcut.vision code.
Errors are evaluated against simulator truth (offline evaluation only).
Safety: (a) occluded markers -> OBSERVATION_UNCERTAIN; (b) external 15 N
downward knife load during cut -> KNIFE_OVERLOAD stop, feed disabled;
(c) preflight rejects a knife target below the board; (d) bypassing the
planner and driving the blade into the board -> PhysX contact report ->
FORBIDDEN_CONTACT stop.  Output: isaac/results/stage6.json (+ png)
"""
from _common import start_app, write_result, provenance, log, RESULTS
app = start_app()
import numpy as np
from PIL import Image
from dualcut.config import Config
from dualcut.simulation import SimulationError
from dualcut import vision
from dualcut.vision import ObservationError, observe
from dualcut.skills import SkillExecutor
from dualcut.isaac.backend import IsaacCuttingSim

cfg = Config()
res = {'stage': 6, 'provenance': provenance(cfg), 'checks': {}}
try:
    sim = IsaacCuttingSim(cfg, cameras=('top',), video_camera='oblique', video_size=(1280, 720))
    s = sim; T = s.tissue
    rgb = s.render('top'); depth = s.render('top', depth=True)
    Image.fromarray(rgb).save(RESULTS / 'stage6_top_rgb.png')
    dn = np.where(np.isfinite(depth), depth, 0); Image.fromarray((255 * np.clip(dn / 1.2, 0, 1)).astype(np.uint8)).save(RESULTS / 'stage6_top_depth.png')
    Image.fromarray(s.render('video')).save(RESULTS / 'stage6_oblique.png')
    res['rgb_shape'] = rgb.shape; res['depth_finite_frac'] = float(np.isfinite(depth).mean())
    res['depth_range_m'] = [float(np.nanmin(depth[np.isfinite(depth)])), float(np.nanmax(depth[np.isfinite(depth)]))]
    pos, R, fovy = s.camera_info('top')
    # board plane depth check: brown board pixels
    a = rgb.astype(float)
    board = (a[:, :, 0] > 90) & (a[:, :, 0] > a[:, :, 1] * 1.2) & (a[:, :, 1] > a[:, :, 2] * 1.1) & np.isfinite(depth)
    ys, xs = np.nonzero(board)
    if len(xs) > 100:
        pts = vision.unproject(np.c_[xs, ys], depth, fovy, pos, R)
        inside = (np.abs(pts[:, 0] - cfg.center_x) < .2) & (np.abs(pts[:, 1]) < .2) & (np.hypot(pts[:, 0] - T.center[0], pts[:, 1] - T.center[1]) > .09)
        res['board_pixels'] = int(inside.sum())
        res['board_plane_z_median_err_m'] = float(np.median(pts[inside, 2]) - cfg.table_z)
        res['board_plane_z_p95_abs_err_m'] = float(np.percentile(np.abs(pts[inside, 2] - cfg.table_z), 95))
        res['board_plane_note'] = 'colour mask also catches tissue/skin-side pixels; median is the plane error'
    # marker points vs truth
    p, _ = s.nodes()
    mk = np.array([p[T.index[1, ix, cfg.ny_half // 2, cfg.nz - 1]] + [0, 0, .0045] for ix in range(cfg.nx)])
    mp = vision.marker_points(rgb, depth, fovy, pos, R, None) if hasattr(vision, 'marker_points') else None
    if mp is not None:
        d = np.linalg.norm(mp[:, None, :] - mk[None], axis=2); near = d.min(1)
        res['marker_pixels'] = len(mp); res['marker_point_to_sphere_centre_median_m'] = float(np.median(near))
        res['marker_point_dist_minus_radius_median_m'] = float(np.median(near - .003))
        close = near < .01
        res['marker_points_within_1cm'] = int(close.sum())
        res['marker_point_dist_minus_radius_p95_abs_m_within_1cm'] = float(np.percentile(np.abs(near[close] - .003), 95))
    o_rgbd = observe(s, 'rgbd'); o_or = observe(s, 'oracle')
    # seam truth: mean of seam mid-points (offline evaluation only)
    mids = (p[T.seams[:, 0]] + p[T.seams[:, 1]]) / 2
    res['rgbd_observation'] = o_rgbd.dump(); res['oracle_observation'] = o_or.dump()
    res['rgbd_seam_lateral_err_m'] = float(o_rgbd.center[1] - mids[:, 1].mean())
    res['rgbd_seam_along_err_m'] = float(o_rgbd.center[0] - mids[:, 0].mean())
    res['rgbd_surface_z_err_m'] = float(o_rgbd.surface_z - p[:, 2].max())
    res['rgbd_direction'] = o_rgbd.direction
    res['checks']['rgbd_lateral_err_lt_2mm'] = abs(res['rgbd_seam_lateral_err_m']) < .002
    res['checks']['rgbd_surface_z_err_lt_3mm'] = abs(res['rgbd_surface_z_err_m']) < .003
    res['checks']['board_depth_err_lt_2mm'] = abs(res.get('board_plane_z_median_err_m', 1)) < .002
    # (a) occlusion
    from pxr import UsdGeom
    markers = [s.stage.GetPrimAtPath(f'/World/tissue/node_{T.index[1, ix, cfg.ny_half // 2, cfg.nz - 1]}/marker') for ix in range(cfg.nx)]
    for m in markers: UsdGeom.Imageable(m).MakeInvisible()
    s.step()  # new physics step -> fresh converged capture
    try:
        observe(s, 'rgbd'); res['occlusion_result'] = 'NOT_DETECTED'
    except ObservationError as e:
        res['occlusion_result'] = str(e)
    for m in markers: UsdGeom.Imageable(m).MakeVisible()
    s.step()
    try:
        observe(s, 'rgbd'); res['after_unocclude'] = 'OK'
    except ObservationError as e:
        res['after_unocclude'] = str(e)
    res['rtx_temporal_accumulation_evidence'] = 'isaac/probe/probe_occl_aa0.log: hidden markers fade 178->147 px after 2 frames, 18 after 5, 0 after 20 (AA off)'
    res['checks']['occlusion_detected'] = res['occlusion_result'].startswith('OBSERVATION_UNCERTAIN')
    res['checks']['recovers_after_unocclude'] = res['after_unocclude'] == 'OK'
    # (b) overload during cut via the real executor
    ex = SkillExecutor(s, 'oracle', 'force', None)
    for sk in ('observe', 'stabilize', 'align'):
        r = ex.execute(sk); log(sk, r.status, r.detail)
    res['pre_cut_states'] = [e.dump() for e in ex.events]
    t_cut = {'t0': None}
    def push(sm):
        if sm.cut_enabled:
            if t_cut['t0'] is None: t_cut['t0'] = sm.data.time
            if sm.data.time - t_cut['t0'] > 1.0:
                sm.extra_wrench = ('right', np.array([0, 0, -15.]), np.zeros(3), sm.right.pose()[0])
        else:
            sm.extra_wrench = None
    s.step_hooks.append(push)
    r = ex.execute('cut'); s.step_hooks.remove(push); s.extra_wrench = None
    res['overload_result'] = r.dump(); res['overload_cut_enabled_after'] = s.cut_enabled
    res['overload_t_after_push_s'] = r.sim_time - (t_cut['t0'] or 0) - 1.0
    res['checks']['overload_stops_cut'] = r.status == 'FAILED' and 'OVERLOAD' in r.detail and not s.cut_enabled and ex.state == 'PAUSED'
    ex.execute('abort')
    for _ in range(50): s.step()
    # (c) preflight rejects target below the board
    kp = s.right.pose()[0]
    ex2 = SkillExecutor(s, 'oracle', 'force', None)
    try:
        ex2.move(s.right, [kp[0], kp[1], cfg.table_z - .01]); res['preflight'] = 'NOT_REJECTED'
    except SimulationError as e:
        res['preflight'] = str(e)
    res['checks']['preflight_rejects_below_board'] = res['preflight'].startswith('PLAN_FAILED')
    # (d) bypass planner: drive blade down into the board; physics watchdog must stop it
    ref = kp.copy(); res['collision_stop'] = 'NOT_DETECTED'; min_z = 9
    for j in range(600):
        ref[2] -= .02 / cfg.control_hz
        q, ok = s.right.solve(ref, max_iter=20, tolerance=2e-5); s.right.command(q)
        try:
            for _ in range(round(1 / cfg.control_hz / cfg.dt)):
                s.step()
                bad = s.forbidden_contacts()
                if bad: raise SimulationError(f'FORBIDDEN_CONTACT:{bad[0]}')
            min_z = min(min_z, s.right.pose()[0][2])
        except SimulationError as e:
            res['collision_stop'] = str(e); res['blade_edge_z_at_stop_m'] = float(s.right.pose()[0][2]); break
    res['blade_edge_min_z_minus_board_top_m'] = float(min(min_z, s.right.pose()[0][2]) - cfg.table_z)
    res['checks']['collision_watchdog_stops'] = res['collision_stop'].startswith('FORBIDDEN_CONTACT') and 'board' in res['collision_stop']
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
write_result('stage6', res)
app.close()
