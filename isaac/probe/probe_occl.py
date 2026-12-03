import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from _common import start_app, log, RESULTS
app = start_app()
import numpy as np
import carb
st = carb.settings.get_settings()
mode = os.environ.get('AA', '0')
log('aa before', st.get('/rtx/post/aa/op'), 'dlss', st.get('/rtx/post/dlss/execMode'))
if mode != 'keep':
    st.set_int('/rtx/post/aa/op', int(mode))
log('aa after', st.get('/rtx/post/aa/op'))
from PIL import Image
from pxr import UsdGeom
from dualcut.config import Config
from dualcut import vision
from dualcut.isaac.backend import IsaacCuttingSim
cfg = Config(); sim = IsaacCuttingSim(cfg, arms=(), with_tissue=True, cameras=('top',)); T = sim.tissue
def count(rgb):
    a = rgb.astype(float); return int(((a[:, :, 1] > 110) & (a[:, :, 2] > 110) & (a[:, :, 0] < .65 * np.minimum(a[:, :, 1], a[:, :, 2]))).sum())
log('before', count(sim.render('top')))
markers = [sim.stage.GetPrimAtPath(f'/World/tissue/node_{T.index[1, ix, cfg.ny_half // 2, cfg.nz - 1]}/marker') for ix in range(cfg.nx)]
log('valid', [m.IsValid() for m in markers])
for m in markers: UsdGeom.Imageable(m).MakeInvisible()
for w in (0, 1, 2, 5, 20):
    rgb = sim.render('top', warmup=w); log('invisible warmup', w, count(rgb))
Image.fromarray(rgb).save(os.path.join(os.path.dirname(__file__), 'occl.png'))
for m in markers: m.GetAttribute('visibility').Set('inherited')
for m in markers: m.SetActive(False)
for w in (1, 5): log('inactive warmup', w, count(sim.render('top', warmup=w)))
app.close()
