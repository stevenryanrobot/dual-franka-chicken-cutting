"""Verify knife_model='box' scene XML is byte-identical to the legacy tools
(tools.py at a reference git revision, default HEAD)."""
import sys,subprocess,types,importlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
from dualcut.config import Config
from dualcut import scene,tools
from dualcut.tissue import Tissue
rev=sys.argv[1] if len(sys.argv)>1 else 'HEAD'
src=subprocess.run(['git','show',f'{rev}:src/dualcut/tools.py'],cwd=ROOT,capture_output=True,text=True,check=True).stdout
legacy=types.ModuleType('dualcut.tools_legacy');legacy.__package__='dualcut';exec(compile(src,'tools_legacy','exec'),legacy.__dict__)
ok=True
for cfg in (Config(),Config(knife_half_length=.06,center_x=.5,table_z=.1)):
    t=Tissue(cfg);new=scene.build_scene(cfg,t)
    scene.tools=legacy;old=scene.build_scene(cfg,t);scene.tools=tools
    same=new==old;ok&=same;print('identical' if same else 'DIFFERENT',len(new))
sys.exit(0 if ok else 1)
