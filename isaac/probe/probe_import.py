import sys, os

from isaacsim import SimulationApp
app = SimulationApp({"headless": True})
import omni.kit.commands, omni.usd
from pxr import Usd, UsdPhysics, PhysxSchema
from dualcut.config import Config
from dualcut.isaac.mjcf_arm import write_arm_mjcf
cfg = Config()
path = write_arm_mjcf('right', cfg, os.path.join(os.path.dirname(os.path.abspath(__file__)),'../generated'))
status, ic = omni.kit.commands.execute("MJCFCreateImportConfig")
ic.merge_fixed_joints = False; ic.fix_base = True; ic.import_inertia_tensor = True
ic.self_collision = False; ic.make_default_prim = False; ic.create_physics_scene = True
print('IC attrs', [a for a in dir(ic) if not a.startswith('_')])
st, prim_path = omni.kit.commands.execute("MJCFCreateAsset", mjcf_path=str(path), import_config=ic, prim_path="/World/right")
print('IMPORT', st, prim_path)
stage = omni.usd.get_context().get_stage()
for p in stage.Traverse():
    apis = [s for s in p.GetAppliedSchemas()]
    t = p.GetTypeName()
    if t in ('Mesh',) : continue
    print(p.GetPath(), t, apis[:6])
    if p.IsA(UsdPhysics.RevoluteJoint) or p.IsA(UsdPhysics.FixedJoint):
        for a in p.GetAttributes():
            if 'drive' in a.GetName() or 'limit' in a.GetName() or 'body' in a.GetName().lower():
                print('   ', a.GetName(), a.Get())
        for r in p.GetRelationships(): print('   rel', r.GetName(), r.GetTargets())
app.close()
