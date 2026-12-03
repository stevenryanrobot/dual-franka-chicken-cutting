"""Author the dual-Panda cutting scene directly with the USD Physics / PhysX
schemas (Isaac Sim 5.1.0).

Why not the MJCF importer: on this machine ``MJCFCreateAsset`` crashed on the
Menagerie meshes (``Failed to open layer .../link1_tmp/link1.tmp.usd`` then
a fatal NULL stage) and wrote ``*_tmp`` folders into ``assets/``.  Building
the articulation here from the same MJCF keeps geometry, inertia, joint
ranges, actuator gains and the tool offsets identical to the MuJoCo backend.

Must be imported only after ``SimulationApp`` has started (needs ``pxr``).
"""
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from pxr import Gf, PhysxSchema, Sdf, Usd, UsdGeom, UsdPhysics, UsdShade, Vt

from ..config import ROOT
from .kinematics import PandaKinematics, quat_wxyz_to_mat, mat_to_quat_wxyz, _vec
from .mjcf_arm import TOOLS, build_arm_mjcf

MESHDIR = ROOT / 'assets/franka_emika_panda/assets'
BASE_Y = {'left': -.40, 'right': .40}
# Collision groups mirror scene.py contype/conaffinity:
#   tissue(2) touches board/floor/pad/robot, not itself, not the blade.
#   blade(8) touches board, robot, pad.  robot(1), pad(16), env(4).
GROUPS = ('robot', 'tissue', 'env', 'blade', 'pad')
FILTERS = {'tissue': ('tissue', 'blade')}


# ----------------------------------------------------------------- meshes
_mesh_cache = {}


def load_mesh(path):
    path = Path(path)
    if path in _mesh_cache:
        return _mesh_cache[path]
    if path.suffix.lower() == '.obj':
        verts, faces = [], []
        for line in path.read_text().splitlines():
            if line.startswith('v '):
                verts.append([float(v) for v in line.split()[1:4]])
            elif line.startswith('f '):
                idx = [int(tok.split('/')[0]) for tok in line.split()[1:]]
                idx = [i - 1 if i > 0 else len(verts) + i for i in idx]
                for k in range(1, len(idx) - 1):
                    faces.append([idx[0], idx[k], idx[k + 1]])
        v, f = np.array(verts, float), np.array(faces, int)
    elif path.suffix.lower() == '.stl':
        data = path.read_bytes()
        n = int(np.frombuffer(data[80:84], np.uint32)[0])
        if 84 + 50 * n == len(data):
            rec = np.frombuffer(data[84:84 + 50 * n], dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]))
            tri = rec['v'].reshape(-1, 3).astype(float)
        else:
            tri = np.array([[float(x) for x in l.split()[1:4]] for l in data.decode().splitlines() if l.strip().startswith('vertex')])
        v, inv = np.unique(np.round(tri, 7), axis=0, return_inverse=True)
        f = inv.reshape(-1, 3)
    else:
        raise ValueError(f'unsupported mesh {path}')
    # weld duplicated OBJ vertices (Menagerie OBJs store per-corner copies)
    v2, inv = np.unique(np.round(v, 7), axis=0, return_inverse=True)
    f = inv.reshape(-1)[f]
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 0] != f[:, 2])]
    _mesh_cache[path] = (v2, f)
    return v2, f


# ----------------------------------------------------------------- helpers
def _xform(prim_xformable, pos, R):
    x = UsdGeom.Xformable(prim_xformable)
    x.ClearXformOpOrder()
    x.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*map(float, pos)))
    q = mat_to_quat_wxyz(R)
    x.AddOrientOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Quatd(float(q[0]), Gf.Vec3d(*map(float, q[1:]))))


def _quatf(R):
    q = mat_to_quat_wxyz(R)
    return Gf.Quatf(float(q[0]), Gf.Vec3f(*map(float, q[1:])))


class MaterialLib:
    def __init__(self, stage, root='/World/Looks'):
        self.stage = stage; self.root = root; self.cache = {}

    def get(self, rgba, roughness=.5, metallic=0.):
        key = tuple(round(float(c), 3) for c in rgba[:3]) + (roughness, metallic)
        if key in self.cache:
            return self.cache[key]
        path = f'{self.root}/m{len(self.cache)}'
        mat = UsdShade.Material.Define(self.stage, path)
        sh = UsdShade.Shader.Define(self.stage, path + '/s')
        sh.CreateIdAttr('UsdPreviewSurface')
        sh.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*map(float, rgba[:3])))
        sh.CreateInput('roughness', Sdf.ValueTypeNames.Float).Set(roughness)
        sh.CreateInput('metallic', Sdf.ValueTypeNames.Float).Set(metallic)
        mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), 'surface')
        self.cache[key] = mat
        return mat

    def bind(self, prim, rgba, **kw):
        UsdShade.MaterialBindingAPI.Apply(prim)
        UsdShade.MaterialBindingAPI(prim).Bind(self.get(rgba, **kw))
        UsdGeom.Gprim(prim).CreateDisplayColorAttr([Gf.Vec3f(*map(float, rgba[:3]))])


def physics_material(stage, path, mu, combine='max'):
    m = UsdShade.Material.Define(stage, path)
    api = UsdPhysics.MaterialAPI.Apply(m.GetPrim())
    api.CreateStaticFrictionAttr(mu); api.CreateDynamicFrictionAttr(mu); api.CreateRestitutionAttr(0.)
    px = PhysxSchema.PhysxMaterialAPI.Apply(m.GetPrim())
    px.CreateFrictionCombineModeAttr(combine); px.CreateRestitutionCombineModeAttr('min')
    return m


def bind_physics_material(prim, mat):
    UsdShade.MaterialBindingAPI.Apply(prim)
    UsdShade.MaterialBindingAPI(prim).Bind(mat, UsdShade.Tokens.weakerThanDescendants, 'physics')


class Groups:
    def __init__(self, stage, root='/World/collision_groups'):
        self.g = {}; self.inc = {}
        for name in GROUPS:
            self.g[name] = UsdPhysics.CollisionGroup.Define(stage, f'{root}/{name}')
        for a, bs in FILTERS.items():
            rel = self.g[a].CreateFilteredGroupsRel()
            for b in bs:
                rel.AddTarget(self.g[b].GetPath())

    def add(self, name, prim):
        if name not in self.inc:
            self.inc[name] = Usd.CollectionAPI.Apply(self.g[name].GetPrim(), 'colliders').CreateIncludesRel()
        self.inc[name].AddTarget(prim.GetPath())


# ----------------------------------------------------------------- arms
def _materials_from_mjcf(root):
    mats = {}
    for m in root.iter('material'):
        if m.get('name'):
            mats[m.get('name')] = _vec(m.get('rgba'), [.8, .8, .8, 1])
    return mats


def _mass_props(body_el):
    inert = body_el.find('inertial')
    if inert is None:
        return None
    mass = float(inert.get('mass')); com = _vec(inert.get('pos'), [0, 0, 0])
    if inert.get('fullinertia'):
        xx, yy, zz, xy, xz, yz = _vec(inert.get('fullinertia'), [])
        I = np.array([[xx, xy, xz], [xy, yy, yz], [xz, yz, zz]])
        w, V = np.linalg.eigh(I)
        if np.linalg.det(V) < 0:
            V[:, 0] *= -1
        return mass, com, w, V
    return mass, com, _vec(inert.get('diaginertia'), []), np.eye(3)


def build_arm(stage, side, cfg, mats, groups, phys_mat, root='/World', visual=True, drive_scale=1.0):
    """Create one Panda articulation (7 revolute + fixed tool link)."""
    text = build_arm_mjcf(side, cfg)
    mj = ET.fromstring(text)
    color = _materials_from_mjcf(mj)
    base = np.array([0., BASE_Y[side], 0.])
    kin = PandaKinematics(text, base)
    poses = kin.link_poses(np.zeros(7))
    art_path = f'{root}/{side}'
    art = UsdGeom.Xform.Define(stage, art_path).GetPrim()
    UsdPhysics.ArticulationRootAPI.Apply(art)
    pa = PhysxSchema.PhysxArticulationAPI.Apply(art)
    pa.CreateEnabledSelfCollisionsAttr(False)
    pa.CreateSolverPositionIterationCountAttr(32); pa.CreateSolverVelocityIterationCountAttr(4)
    pa.CreateSleepThresholdAttr(0.); pa.CreateStabilizationThresholdAttr(0.)
    # Actuator gains from Menagerie <general> (gainprm, biasprm).
    acts = {a.get('joint'): a for a in mj.iter('general') if a.get('joint')}
    cls_general = mj.find("default/default[@class='panda']/general")
    joint_cls = mj.find("default/default[@class='panda']/joint")
    j_damping = float(joint_cls.get('damping')); j_arm = float(joint_cls.get('armature'))
    parent = None; joint_count = 0
    for body_el in mj.iter('body'):
        name = body_el.get('name')
        p, R = poses[name]
        link = UsdGeom.Xform.Define(stage, f'{art_path}/{name}').GetPrim()
        _xform(link, p, R)
        UsdPhysics.RigidBodyAPI.Apply(link)
        prb = PhysxSchema.PhysxRigidBodyAPI.Apply(link)
        prb.CreateLinearDampingAttr(0.); prb.CreateAngularDampingAttr(0.)
        prb.CreateMaxDepenetrationVelocityAttr(1.0)
        mp = _mass_props(body_el)
        mapi = UsdPhysics.MassAPI.Apply(link)
        mass, com, diag, V = mp
        mapi.CreateMassAttr(mass); mapi.CreateCenterOfMassAttr(Gf.Vec3f(*map(float, com)))
        mapi.CreateDiagonalInertiaAttr(Gf.Vec3f(*map(float, diag))); mapi.CreatePrincipalAxesAttr(_quatf(V))
        # geoms
        for gi, g in enumerate([e for e in body_el if e.tag == 'geom']):
            cls = g.get('class', '')
            gpath = f'{art_path}/{name}/{"vis" if cls == "visual" else "col"}_{gi}'
            gtype = g.get('type', 'mesh' if g.get('mesh') else 'sphere')
            if cls.startswith('fingertip'):
                continue
            if gtype == 'mesh':
                if cls == 'visual' and not visual:
                    continue
                mesh_name = g.get('mesh')
                fname = next((m.get('file') for m in mj.iter('mesh') if (m.get('name') or Path(m.get('file')).stem) == mesh_name), None)
                v, f = load_mesh(MESHDIR / fname)
                m = UsdGeom.Mesh.Define(stage, gpath)
                m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(v.astype(np.float32)))
                m.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(f), 3, np.int32)))
                m.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(f.reshape(-1).astype(np.int32)))
                m.CreateSubdivisionSchemeAttr('none')
                prim = m.GetPrim()
                if cls == 'visual':
                    mats.bind(prim, color.get(g.get('material'), [.8, .8, .8, 1]), roughness=.4)
                else:
                    UsdPhysics.CollisionAPI.Apply(prim)
                    UsdPhysics.MeshCollisionAPI.Apply(prim).CreateApproximationAttr('convexHull')
                    groups.add('robot', prim)
                    if visual:
                        UsdGeom.Imageable(prim).MakeInvisible()
                    else:
                        mats.bind(prim, [.85, .86, .88, 1])
                continue
            # primitive tool geoms (no class): visible + colliding
            rgba = _vec(g.get('rgba'), [.5, .5, .5, 1])
            if gtype == 'box':
                hs = _vec(g.get('size'), []); pos = _vec(g.get('pos'), [0, 0, 0])
                c = UsdGeom.Cube.Define(stage, gpath); c.CreateSizeAttr(2.0)
                x = UsdGeom.Xformable(c); x.AddTranslateOp().Set(Gf.Vec3d(*map(float, pos)))
                x.AddScaleOp().Set(Gf.Vec3f(*map(float, hs)))
            elif gtype == 'capsule':
                a, b = np.split(_vec(g.get('fromto'), []), 2); r = float(g.get('size').split()[0])
                L = np.linalg.norm(b - a); zax = (b - a) / L
                xax = np.cross([1, 0, 0] if abs(zax[0]) < .9 else [0, 1, 0], zax); xax /= np.linalg.norm(xax)
                Rz = np.stack([xax, np.cross(zax, xax), zax], axis=1)
                c = UsdGeom.Capsule.Define(stage, gpath); c.CreateRadiusAttr(r); c.CreateHeightAttr(L); c.CreateAxisAttr('Z')
                _xform(c, (a + b) / 2, Rz)
            else:
                raise ValueError(gtype)
            prim = c.GetPrim()
            mats.bind(prim, [.62, .66, .70, 1] if g.get('name') == 'knife_blade' else rgba, roughness=.45 if g.get('name') == 'knife_blade' else .5,
                      metallic=.35 if g.get('name') == 'knife_blade' else 0.)
            UsdPhysics.CollisionAPI.Apply(prim)
            gname = g.get('name')
            groups.add('blade' if gname == 'knife_blade' else 'pad' if gname == 'hold_pad' else 'robot', prim)
            if gname == 'hold_pad':
                bind_physics_material(prim, phys_mat['pad'])
        # joint to parent
        if parent is None:
            j = UsdPhysics.FixedJoint.Define(stage, f'{art_path}/root_joint')
            j.CreateBody1Rel().SetTargets([link.GetPath()])
            j.CreateLocalPos0Attr(Gf.Vec3f(*map(float, base))); j.CreateLocalRot0Attr(Gf.Quatf(1, 0, 0, 0))
            j.CreateLocalPos1Attr(Gf.Vec3f(0, 0, 0)); j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))
        else:
            jel = body_el.find('joint')
            bpos = _vec(body_el.get('pos'), [0, 0, 0]); bR = quat_wxyz_to_mat(_vec(body_el.get('quat'), [1, 0, 0, 0]))
            if jel is not None:
                jn = jel.get('name')
                j = UsdPhysics.RevoluteJoint.Define(stage, f'{art_path}/{name}/{jn}')
                j.CreateAxisAttr('Z')
                rng = np.degrees(_vec(jel.get('range'), _vec(joint_cls.get('range'), [])))
                j.CreateLowerLimitAttr(float(rng[0])); j.CreateUpperLimitAttr(float(rng[1]))
                j.CreateBody0Rel().SetTargets([parent.GetPath()]); j.CreateBody1Rel().SetTargets([link.GetPath()])
                j.CreateLocalPos0Attr(Gf.Vec3f(*map(float, bpos))); j.CreateLocalRot0Attr(_quatf(bR))
                j.CreateLocalPos1Attr(Gf.Vec3f(0, 0, 0)); j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))
                a = acts[jn]
                kp = float(a.get('gainprm').split()[0]); kv = -float(a.get('biasprm').split()[2])
                frange = _vec(a.get('forcerange') or cls_general.get('forcerange'), [])
                d = UsdPhysics.DriveAPI.Apply(j.GetPrim(), 'angular')
                d.CreateTypeAttr('force')
                # USD angular drive gains are per degree.
                d.CreateStiffnessAttr(drive_scale * kp * np.pi / 180)
                d.CreateDampingAttr(drive_scale * (kv + j_damping) * np.pi / 180)
                d.CreateMaxForceAttr(float(frange[1]))
                d.CreateTargetPositionAttr(0.)
                pj = PhysxSchema.PhysxJointAPI.Apply(j.GetPrim())
                pj.CreateArmatureAttr(j_arm); pj.CreateJointFrictionAttr(0.)
                joint_count += 1
            else:
                # Rigid tool mount.  Joint frame on the child is placed at the
                # wrist (hand flange) point with tool-frame orientation, the
                # same site MuJoCo's force/torque sensors use.
                tl, oy = TOOLS[side]['tool_len'], TOOLS[side]['offset_y']
                wrist_child = np.array([0., oy, tl])
                wrist_parent = bpos + bR @ wrist_child
                j = UsdPhysics.FixedJoint.Define(stage, f'{art_path}/{name}/mount')
                j.CreateBody0Rel().SetTargets([parent.GetPath()]); j.CreateBody1Rel().SetTargets([link.GetPath()])
                j.CreateLocalPos0Attr(Gf.Vec3f(*map(float, wrist_parent))); j.CreateLocalRot0Attr(_quatf(bR))
                j.CreateLocalPos1Attr(Gf.Vec3f(*map(float, wrist_child))); j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))
        parent = link
    assert joint_count == 7
    return art_path, kin, text


# ----------------------------------------------------------------- tissue / env
def build_tissue(stage, cfg, tissue, mats, groups, phys_mat, root='/World/tissue'):
    UsdGeom.Xform.Define(stage, root)
    m = cfg.mass / tissue.n
    # MuJoCo slide-joint damping .001 N s/m -> PhysX linear damping (1/s) = c/m
    lin_damp = .001 / m
    paths = []
    marker_nodes = {tissue.index[1, ix, cfg.ny_half // 2, cfg.nz - 1] for ix in range(cfg.nx)}
    for i, p in enumerate(tissue.rest):
        side = 0 if tissue.rest[i, 1] < tissue.center[1] else 1
        path = f'{root}/node_{i}'
        s = UsdGeom.Sphere.Define(stage, path); s.CreateRadiusAttr(cfg.node_radius)
        _xform(s, p, np.eye(3))
        prim = s.GetPrim()
        UsdPhysics.RigidBodyAPI.Apply(prim)
        prb = PhysxSchema.PhysxRigidBodyAPI.Apply(prim)
        prb.CreateLockedRotAxisAttr(7)  # translation-only particle
        prb.CreateLinearDampingAttr(lin_damp); prb.CreateAngularDampingAttr(0.)
        prb.CreateSleepThresholdAttr(0.); prb.CreateStabilizationThresholdAttr(0.)
        prb.CreateMaxDepenetrationVelocityAttr(.5)
        prb.CreateSolverPositionIterationCountAttr(16); prb.CreateSolverVelocityIterationCountAttr(4)
        mapi = UsdPhysics.MassAPI.Apply(prim); mapi.CreateMassAttr(m)
        mapi.CreateDiagonalInertiaAttr(Gf.Vec3f(1e-7, 1e-7, 1e-7))
        UsdPhysics.CollisionAPI.Apply(prim)
        pc = PhysxSchema.PhysxCollisionAPI.Apply(prim)
        pc.CreateContactOffsetAttr(.002); pc.CreateRestOffsetAttr(0.)
        groups.add('tissue', prim)
        bind_physics_material(prim, phys_mat['tissue'])
        mats.bind(prim, [.93, .57, .52, 1] if side == 0 else [.86, .45, .45, 1], roughness=.6)
        if i in marker_nodes:
            mk = UsdGeom.Sphere.Define(stage, path + '/marker'); mk.CreateRadiusAttr(.003)
            UsdGeom.Xformable(mk).AddTranslateOp().Set(Gf.Vec3d(0, 0, .0045))
            mats.bind(mk.GetPrim(), [0, .95, 1, 1], roughness=.9)
        paths.append(path)
    # Visual-only skin per lobe (same triangulation as the MuJoCo skin);
    # vertices are moved to the particle positions before each render.
    skins = []
    for side in (0, 1):
        ids, faces = tissue.surface(side)
        m = UsdGeom.Mesh.Define(stage, f'{root}_skin_{side}')
        m.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(tissue.rest[ids].astype(np.float32)))
        m.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(faces), 3, np.int32)))
        m.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(faces.reshape(-1).astype(np.int32)))
        m.CreateSubdivisionSchemeAttr('none'); m.CreateDoubleSidedAttr(True)
        mats.bind(m.GetPrim(), [.93, .58, .53, 1] if side == 0 else [.88, .50, .48, 1], roughness=.55)
        skins.append((m, np.asarray(ids)))
    return paths, skins


def build_env(stage, cfg, mats, groups, phys_mat):
    board = UsdGeom.Cube.Define(stage, '/World/board'); board.CreateSizeAttr(2.0)
    x = UsdGeom.Xformable(board)
    x.AddTranslateOp().Set(Gf.Vec3d(cfg.center_x, 0, cfg.table_z - .025)); x.AddScaleOp().Set(Gf.Vec3f(.24, .23, .025))
    UsdPhysics.CollisionAPI.Apply(board.GetPrim()); groups.add('env', board.GetPrim())
    bind_physics_material(board.GetPrim(), phys_mat['tissue'])
    mats.bind(board.GetPrim(), [.55, .39, .23, 1], roughness=.8)
    floor = UsdGeom.Cube.Define(stage, '/World/floor'); floor.CreateSizeAttr(2.0)
    x = UsdGeom.Xformable(floor); x.AddTranslateOp().Set(Gf.Vec3d(0, 0, -.04 - .05)); x.AddScaleOp().Set(Gf.Vec3f(2, 2, .05))
    UsdPhysics.CollisionAPI.Apply(floor.GetPrim()); groups.add('env', floor.GetPrim())
    mats.bind(floor.GetPrim(), [.86, .88, .90, 1], roughness=.9)


def build_lights(stage):
    from pxr import UsdLux
    d = UsdLux.DistantLight.Define(stage, '/World/sun'); d.CreateIntensityAttr(1600); d.CreateAngleAttr(1.0)
    UsdGeom.Xformable(d).AddRotateXYZOp().Set(Gf.Vec3f(-35, 20, 0))
    dome = UsdLux.DomeLight.Define(stage, '/World/dome'); dome.CreateIntensityAttr(350)


def camera_pose(name, cfg):
    """Same camera placements as scene.py (MuJoCo xyaxes; looks along -z)."""
    if name == 'top':
        cp = np.array([.9, .22, .45]); cz = cp - np.array([cfg.center_x, 0, .14])
        fovy = 45.
    elif name == 'overview':
        cp = np.array([1.35, -1.3, 1.15]); cz = cp - np.array([cfg.center_x, 0, .22]); fovy = 46.
    elif name == 'oblique':  # presentation camera for the video, closer to the cut
        cp = np.array([.84, -.40, .47]); cz = cp - np.array([cfg.center_x, 0, cfg.table_z + .06]); fovy = 40.
    elif name == 'front':  # knife side, front-right, close
        cp = np.array([.78, .30, .34]); cz = cp - np.array([cfg.center_x, 0, cfg.table_z + .03]); fovy = 34.
    elif name == 'showcase':  # boss's spec: from the +x end, obliquely above, along the seam
        cp = np.array([.74, .10, .34]); cz = cp - np.array([cfg.center_x, 0, .14]); fovy = 42.
    elif name == 'end':  # looking along the seam (-x), shows the cut plane
        cp = np.array([.80, .10, .30]); cz = cp - np.array([cfg.center_x, 0, cfg.table_z + .02]); fovy = 30.
    else:
        raise KeyError(name)
    cz = cz / np.linalg.norm(cz)
    cx = np.cross([0, 0, 1], cz); cx /= np.linalg.norm(cx); cy = np.cross(cz, cx)
    return cp, np.stack([cx, cy, cz], axis=1), fovy
