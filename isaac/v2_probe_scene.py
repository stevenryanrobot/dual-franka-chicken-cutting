"""v2 scene probe: build the knife_6 + fillet scene from the compiled MuJoCo
v2 model, check link/TCP poses against MuJoCo FK of the planning model,
render the cameras.  Output: isaac/results/v2_probe_scene.json + png."""
import argparse
from _common import start_app, write_result, provenance, log, RESULTS
ap = argparse.ArgumentParser(); ap.add_argument('--steps', type=int, default=0); ap.add_argument('--tag', default='')
args, _ = ap.parse_known_args()
app = start_app()
import time
import numpy as np
import mujoco as mj
from PIL import Image
from dualcut.config import Config
from dualcut.isaac.backend_v2 import IsaacV2Sim

cfg = Config.load(None, tissue_model='fillet', knife_model='knife6')
res = {'provenance': provenance(cfg), 'checks': {}}
t0 = time.perf_counter()
try:
    sim = IsaacV2Sim(cfg, cameras=('top',), video_cameras=('v2_over', 'v2_close', 'v2_wide'))
    res['build_s'] = time.perf_counter() - t0
    res['link_names'] = sim.link_names; res['dof_names'] = sim.dof_names
    # FK check: Isaac link poses vs MuJoCo planning model at the measured q
    m = sim.model; d = mj.MjData(m); d.qpos[:] = sim.data.qpos; mj.mj_forward(m, d)
    errs = {}
    for arm in (sim.left, sim.right):
        for li, ln in enumerate(sim.link_names):
            b = m.body(arm.prefix + ln).id
            tf = sim._link_tf[arm.i, li]
            errs[arm.prefix + ln] = float(np.linalg.norm(tf[:3] - d.xpos[b]))
        sid = m.site(arm.prefix + 'tcp').id
        errs[arm.prefix + 'tcp'] = float(np.linalg.norm(arm.pose()[0] - d.site_xpos[sid]))
        errs[arm.prefix + 'tcp_rot'] = float(np.linalg.norm(arm.pose()[1] - d.site_xmat[sid].reshape(3, 3)))
    res['fk_err_m'] = errs
    res['checks']['fk_matches_mujoco_1e-5'] = max(errs.values()) < 1e-5
    res['force_bias'] = {k: v for k, v in sim.force_bias.items()}
    p, _ = sim.nodes(); res['node_z_min'] = float(p[:, 2].min()); res['n_nodes'] = len(p)
    res['tool_mass_expected'] = {'right': float(m.body_mass[m.body('right_tool').id]), 'left': float(m.body_mass[m.body('left_tool').id])}
    for k in range(args.steps):
        sim.step()
    t1 = time.perf_counter()
    for n in ('top', 'v2_over', 'v2_close', 'v2_wide'):
        img = sim.render(n)
        Image.fromarray(img).save(RESULTS / f'v2_probe_{n}{args.tag}.png')
    dep = sim.render('top', depth=True)
    res['top_depth_center'] = float(dep[dep.shape[0] // 2, dep.shape[1] // 2])
    res['render_s'] = time.perf_counter() - t1
    t1 = time.perf_counter()
    for _ in range(200):
        sim.step()
    res['step_ms'] = (time.perf_counter() - t1) / 200 * 1e3
    res['meat_stats'] = sim.meat.mr.stats if sim.meat else None
    res['status'] = 'PASS' if all(res['checks'].values()) else 'FAIL'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
write_result('v2_probe_scene' + args.tag, res)
app.close()
