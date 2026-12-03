"""Isaac Sim still for figs/overview (5_isaac_overview.png): same default v2
scene, same skill sequence as scripts/make_overview_figs.py (observe ->
stabilize -> align, rgbd), rendered from the same viewpoint (pinhole, 45 deg
vertical fov, 2400x1350). Saves the RGB image and the world anchor poses of
the mirrored planning model (measured Isaac joint state + nodes), which the
MuJoCo-side script projects with the same pinhole for the annotations.
Rendering only - no physics/control change.
Usage: ./run_isaac.sh v2_overview_fig.py --out DIR"""
import argparse, json
from pathlib import Path
from _common import start_app, log
ap = argparse.ArgumentParser(); ap.add_argument('--out', required=True)
args, _ = ap.parse_known_args()
app = start_app()
import numpy as np
import mujoco as mj
from PIL import Image
from dualcut.config import Config
from dualcut.isaac.backend_v2 import IsaacV2Sim
from dualcut.isaac import v2_model as vm
from dualcut.skills import SkillExecutor

W, H = 2400, 1350
LOOK, POS, FOVY = np.array([.4, 0, .4]), np.array([1.7, .6, 1.2]), 45.   # = make_overview_figs overview view
out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
cfg = Config()
res = {}
try:
    sim = IsaacV2Sim(cfg, cameras=('top',))
    R = vm.look_at(POS, LOOK)
    sim._add_camera('fig_over', POS, R, FOVY, (W, H))
    ex = SkillExecutor(sim, 'rgbd', 'force')
    for k in ('observe', 'stabilize', 'align'):
        r = ex.execute(k); log(f'{k} {r.status} {r.detail}'); res[k] = r.status
    img = sim.render('fig_over', warmup=20)
    Image.fromarray(img).save(out / 'isaac_overview_raw.png')
    m = sim.model; d = mj.MjData(m); d.qpos[:] = sim.data.qpos; mj.mj_forward(m, d)
    anchors = {'camera': {'pos': POS.tolist(), 'R': R.tolist(), 'fovy': FOVY, 'size': [W, H]},
               'sites': {n: {'pos': d.site(n).xpos.tolist(), 'R': d.site(n).xmat.reshape(3, 3).tolist()} for n in ('right_wrist', 'left_wrist', 'right_tcp', 'left_tcp')},
               'geoms': {n: d.geom(n).xpos.tolist() for n in ('knife_blade', 'hold_pad')},
               'bodies': {n: d.body(n).xpos.tolist() for n in ('left_link3', 'right_link3', 'left_link0', 'right_link0')},
               'top_cam': {'pos': sim.cameras['top']['pos'].tolist(), 'R': sim.cameras['top']['R'].tolist(), 'fovy': sim.cameras['top']['fovy']},
               'meat_center': sim.nodes()[0].mean(0).tolist(), 'sim_time': float(sim.data.time), 'skills': res}
    json.dump(anchors, open(out / 'isaac_overview_anchors.json', 'w'), indent=1)
    log('ISAAC_FIG_OK')
except Exception:
    import traceback; log(traceback.format_exc())
app.close()
