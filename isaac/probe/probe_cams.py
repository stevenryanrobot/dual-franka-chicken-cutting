import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from _common import start_app, log
app = start_app()
from PIL import Image
from dualcut.config import Config
from dualcut.isaac.backend import IsaacCuttingSim
import numpy as np
cfg = Config(); sim = IsaacCuttingSim(cfg, cameras=tuple(sys.argv[1:] or ['front', 'end']))
# put knife roughly at cutting height for framing
q, ok = sim.right.solve([cfg.center_x, 0, cfg.table_z + .02], max_iter=400); sim.set_arm_state('right', q)
q, ok = sim.left.solve([cfg.center_x, -.027, cfg.table_z + .045], max_iter=400); sim.set_arm_state('left', q)
sim.step()
for c in (sys.argv[1:] or ['front', 'end']):
    Image.fromarray(sim.render(c)).save(os.path.join(os.path.dirname(__file__), f'cam_{c}.png'))
app.close()
