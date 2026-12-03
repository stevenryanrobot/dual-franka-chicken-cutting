"""Lighting probe for the v2 Isaac scene: for several light intensity sets,
render the perception camera and run the unchanged markerless pipeline
(dualcut.vision.meat_points -> estimate_fillet) and compare with the oracle
observation (node positions).  Also stores meat-mask statistics on chicken
vs board pixels.  Output: isaac/results/v2_probe_light.json + png."""
from _common import start_app, write_result, provenance, log, RESULTS
app = start_app()
import numpy as np
from PIL import Image
from dualcut.config import Config
from dualcut.isaac.backend_v2 import IsaacV2Sim
from dualcut import vision

cfg = Config.load(None, tissue_model='fillet', knife_model='knife6')
res = {'provenance': provenance(cfg), 'variants': []}
VARIANTS = [dict(sun=1500, fill=450, dome=420), dict(sun=900, fill=250, dome=250), dict(sun=700, fill=200, dome=180),
            dict(sun=500, fill=150, dome=150), dict(sun=1000, fill=150, dome=120)]
try:
    sim = IsaacV2Sim(cfg, cameras=('top',), video_cameras=('v2_close',))
    orc = vision.observe(sim, 'oracle')
    res['oracle'] = orc.dump()
    for k, L in enumerate(VARIANTS):
        for key, v in L.items():
            sim.builder.lights[key].GetIntensityAttr().Set(float(v))
        sim.step()  # new physics state -> perception warm-up re-renders
        rgb = sim.render('top'); dep = sim.render('top', depth=True)
        Image.fromarray(rgb).save(RESULTS / f'v2_probe_light_top_{k}.png')
        Image.fromarray(sim.render('v2_close')).save(RESULTS / f'v2_probe_light_close_{k}.png')
        a = rgb.astype(float); r, g, b = a[..., 0], a[..., 1], a[..., 2]
        mask = (r > 90) & (r - b > 18) & (b > .45 * r) & (g > .45 * r) & (g < .97 * r)
        cid = sim.model.camera('top').id
        h, w = dep.shape; yy, xx = np.mgrid[0:h, 0:w]
        P = vision.unproject(np.c_[xx.ravel(), yy.ravel()], dep, sim.model.cam_fovy[cid], sim.data.cam_xpos[cid], sim.data.cam_xmat[cid]).reshape(h, w, 3)
        meat = (P[..., 2] > cfg.table_z + .003) & (np.abs(P[..., 0] - cfg.center_x) < .12) & (np.abs(P[..., 1]) < .12)
        board = (np.abs(P[..., 2] - cfg.table_z) < .0015) & (np.abs(P[..., 0] - cfg.center_x) < .2) & (np.abs(P[..., 1]) < .2)
        v = dict(lights=L, meat_px=int(meat.sum()), meat_px_mask_frac=float(mask[meat].mean()), board_px_mask_frac=float(mask[board].mean()),
                 meat_median_rgb=np.median(a[meat], 0), board_median_rgb=np.median(a[board], 0))
        try:
            o = vision.observe(sim, 'rgbd')
            v['rgbd_obs'] = o.dump()
            v['center_err_m'] = float(np.linalg.norm(np.array(o.center) - np.array(orc.center)))
            v['dir_err_deg'] = float(np.degrees(np.arccos(min(1, abs(np.dot(o.direction[:2], orc.direction[:2]))))))
            v['surface_z_err_m'] = float(o.surface_z - orc.surface_z)
        except Exception as e:
            v['rgbd_error'] = repr(e)
        log(v); res['variants'].append(v)
    res['status'] = 'DONE'
except Exception:
    import traceback; res['status'] = 'FAIL'; res['error'] = traceback.format_exc(); log(res['error'])
write_result('v2_probe_light', res)
app.close()
