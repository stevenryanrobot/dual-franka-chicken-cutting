import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from _common import start_app, log, RESULTS
app = start_app()
import time, numpy as np
from PIL import Image
from dualcut.config import Config
from dualcut.isaac.backend import IsaacCuttingSim
cfg = Config()
sim = IsaacCuttingSim(cfg, cameras=('top',), video_camera='oblique', video_size=(1280, 720))
t = time.perf_counter(); rgb = sim.render('top'); log('first top render s', time.perf_counter() - t, 'warm', sim.cameras['top']['warm_frames'], rgb.shape, rgb.mean())
t = time.perf_counter(); d = sim.render('top', True); log('depth', time.perf_counter() - t, d.shape, np.nanmin(d), np.nanmax(d))
t = time.perf_counter(); v = sim.render('video'); log('first video render', time.perf_counter() - t, v.mean())
ts = []
for k in range(5):
    for _ in range(33): sim.step()
    t = time.perf_counter(); v = sim.render('video', warmup=1); ts.append(time.perf_counter() - t)
log('video render times', ts)
# freshness: move right arm in a big way, render with warmup 0/1/2 and compare
Image.fromarray(rgb).save(RESULTS.parent / 'probe/render_top.png'); Image.fromarray(v).save(RESULTS.parent / 'probe/render_oblique.png')
app.close()
