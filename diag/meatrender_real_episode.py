#!/usr/bin/env python3
"""Run scripts/make_video_v2.py UNMODIFIED with meatrender wired in (real
FilletTissue dynamics, real broken/cross_t). scene.py is not changed: the
build_scene used by Simulation is wrapped in this process only, with exactly
the two calls scene.py needs (meatrender.add_assets / add_geoms) and
fillet_skin=0. Usage: diag/meatrender_real_episode.py --out runs/meatrender/x.mp4 [make_video_v2 args]"""
import runpy, sys
import xml.etree.ElementTree as ET
import dualcut.simulation as S
from dualcut import meatrender as mr
from dualcut.config import ROOT
_orig = S.build_scene

def build_with_meat(cfg, tissue):
    if cfg.tissue_model != 'fillet': return _orig(cfg, tissue)
    cfg.fillet_skin = 0
    root = ET.fromstring(_orig(cfg, tissue))
    mr.add_assets(root.find('asset'), tissue); mr.add_geoms(root.find('worldbody'), tissue)
    return ET.tostring(root, encoding='unicode')

S.build_scene = build_with_meat
if '--dump' in sys.argv:                       # save the last rendered state (debug)
    import atexit, numpy as np
    k = sys.argv.index('--dump'); dump = sys.argv[k + 1]; del sys.argv[k:k + 2]
    _ref = mr.MeatRenderer.refresh; last = {}
    def refresh(self, p):
        last.update(p=np.array(p), broken=np.array(self.t.broken), cross_t=np.array(self.t.cross_t)); return _ref(self, p)
    mr.MeatRenderer.refresh = refresh
    atexit.register(lambda: np.savez(dump, **last))
sys.argv = [str(ROOT / 'scripts/make_video_v2.py')] + sys.argv[1:]
runpy.run_path(sys.argv[0], run_name='__main__')
