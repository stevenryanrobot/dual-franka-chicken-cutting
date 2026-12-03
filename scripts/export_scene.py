#!/usr/bin/env python3
"""Generate inspectable MJCF with paths resolved on the current machine."""
import argparse
from pathlib import Path
from dualcut.config import Config
from dualcut.tissue import Tissue
from dualcut.scene import build_scene
p=argparse.ArgumentParser();p.add_argument('--config');p.add_argument('--out',default='runs/scene.xml');a=p.parse_args()
c=Config.load(a.config);out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
out.write_text(build_scene(c,Tissue(c)));print(out)
print('This XML uses local absolute mesh paths. Regenerate after moving computers.')
