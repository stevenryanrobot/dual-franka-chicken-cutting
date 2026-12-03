"""Author the Isaac Sim v2 scene (knife_6 + fillet) from the compiled MuJoCo
v2 model (``v2_model.planning_model``), with USD Physics / PhysX schemas.

Every MuJoCo body of an arm becomes a PhysX articulation link with the
compiled mass, COM and principal inertia; every geom is re-created from the
compiled geom data (type, size, pose, mesh vertices/normals/texcoords,
material/texture).  Rules (same as the MuJoCo scene):
  * contype = conaffinity = 0  -> visual only (no collider).  This includes
    the knife_6 visual mesh: Isaac gets NO knife-mesh collider; the blade is
    the three thin collision boxes + handle/bracket boxes from tools.py.
  * MuJoCo group >= 3 colliders (Panda collision meshes, blade/handle/clamp
    boxes, the hidden board box) are invisible colliders.
  * PhysX collision groups are generated from the (contype, conaffinity)
    classes with MuJoCo's rule (ct1 & ca2) | (ct2 & ca1).
  * friction = compiled geom friction[0], combine max (MuJoCo combines max).
Must be imported after SimulationApp has started (needs pxr).
"""
from pathlib import Path

import numpy as np
import mujoco as mj
from pxr import Gf, PhysxSchema, Sdf, Usd, UsdGeom, UsdPhysics, UsdShade, Vt

from .kinematics import quat_wxyz_to_mat, mat_to_quat_wxyz
from .usd_build import physics_material, bind_physics_material
from . import v2_model as vm

G = mj.mjtGeom


def _ops(prim, pos, R=None, scale=None):
    x = UsdGeom.Xformable(prim); x.ClearXformOpOrder()
    x.AddTranslateOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Vec3d(*map(float, pos)))
    if R is not None:
        q = mat_to_quat_wxyz(R)
        x.AddOrientOp(UsdGeom.XformOp.PrecisionDouble).Set(Gf.Quatd(float(q[0]), Gf.Vec3d(*map(float, q[1:]))))
    if scale is not None:
        x.AddScaleOp().Set(Gf.Vec3f(*map(float, scale)))


def _quatf(R):
    q = mat_to_quat_wxyz(R)
    return Gf.Quatf(float(q[0]), Gf.Vec3f(*map(float, q[1:])))


def _qf(qwxyz):
    q = np.asarray(qwxyz, float); q = q / np.linalg.norm(q)
    return Gf.Quatf(float(q[0]), Gf.Vec3f(*map(float, q[1:])))


class Materials:
    """UsdPreviewSurface materials from MuJoCo materials (rgba, texture,
    specular/shininess/reflectance/emission)."""
    def __init__(self, stage, model, tex_files, root='/World/Looks', emission_gain=1.0):
        self.stage = stage; self.m = model; self.tex = tex_files; self.root = root
        self.cache = {}; self.emission_gain = emission_gain
        self.tex_names = {i: model.texture(i).name for i in range(model.ntex)}

    def _new(self, name, rgba, rough, metal, emission, tex_file):
        path = f'{self.root}/{name}'
        mat = UsdShade.Material.Define(self.stage, path)
        sh = UsdShade.Shader.Define(self.stage, path + '/s'); sh.CreateIdAttr('UsdPreviewSurface')
        sh.CreateInput('roughness', Sdf.ValueTypeNames.Float).Set(float(rough))
        sh.CreateInput('metallic', Sdf.ValueTypeNames.Float).Set(float(metal))
        if tex_file:
            rd = UsdShade.Shader.Define(self.stage, path + '/st'); rd.CreateIdAttr('UsdPrimvarReader_float2')
            rd.CreateInput('varname', Sdf.ValueTypeNames.Token).Set('st')
            def tex(nm, scale):
                t = UsdShade.Shader.Define(self.stage, path + '/' + nm); t.CreateIdAttr('UsdUVTexture')
                t.CreateInput('file', Sdf.ValueTypeNames.Asset).Set(str(tex_file))
                t.CreateInput('st', Sdf.ValueTypeNames.Float2).ConnectToSource(rd.ConnectableAPI(), 'result')
                t.CreateInput('wrapS', Sdf.ValueTypeNames.Token).Set('repeat'); t.CreateInput('wrapT', Sdf.ValueTypeNames.Token).Set('repeat')
                t.CreateInput('sourceColorSpace', Sdf.ValueTypeNames.Token).Set('sRGB')
                t.CreateInput('scale', Sdf.ValueTypeNames.Float4).Set(Gf.Vec4f(*scale))
                t.CreateOutput('rgb', Sdf.ValueTypeNames.Float3)
                return t
            c = tex('tex', (float(rgba[0]), float(rgba[1]), float(rgba[2]), 1.))
            sh.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(c.ConnectableAPI(), 'rgb')
            if emission > 0:
                e = emission * self.emission_gain
                ce = tex('tex_e', (e * float(rgba[0]), e * float(rgba[1]), e * float(rgba[2]), 1.))
                sh.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).ConnectToSource(ce.ConnectableAPI(), 'rgb')
        else:
            sh.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*map(float, rgba[:3])))
            if emission > 0:
                e = emission * self.emission_gain
                sh.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(*(e * float(c) for c in rgba[:3])))
        if rgba[3] < 1:
            sh.CreateInput('opacity', Sdf.ValueTypeNames.Float).Set(float(rgba[3]))
        mat.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), 'surface')
        return mat

    def for_material(self, matid):
        key = ('mat', int(matid))
        if key not in self.cache:
            m = self.m; i = int(matid)
            rgba = m.mat_rgba[i]; shin = float(m.mat_shininess[i]); refl = float(m.mat_reflectance[i])
            texid = int(m.mat_texid[i, 1]) if m.mat_texid.ndim == 2 else int(m.mat_texid[i])
            tex_file = self.tex.get(self.tex_names.get(texid)) if texid >= 0 else None
            rough = float(np.clip(1 - .8 * shin, .12, .9)); metal = float(np.clip(5 * refl, 0, .8))
            self.cache[key] = self._new(f'mj_{m.material(i).name}', rgba, rough, metal, float(m.mat_emission[i]), tex_file)
        return self.cache[key]

    def for_rgba(self, rgba, rough=.5, metal=0.):
        key = ('rgba',) + tuple(round(float(c), 3) for c in rgba) + (rough, metal)
        if key not in self.cache:
            self.cache[key] = self._new(f'rgba{len(self.cache)}', np.asarray(rgba, float), rough, metal, 0., None)
        return self.cache[key]

    def bind_geom(self, prim, g):
        m = self.m
        mat = self.for_material(m.geom_matid[g]) if m.geom_matid[g] >= 0 else self.for_rgba(m.geom_rgba[g])
        UsdShade.MaterialBindingAPI.Apply(prim); UsdShade.MaterialBindingAPI(prim).Bind(mat)

    def bind(self, prim, mat):
        UsdShade.MaterialBindingAPI.Apply(prim); UsdShade.MaterialBindingAPI(prim).Bind(mat)


class CollisionClasses:
    """One PhysX collision group per MuJoCo (contype, conaffinity) class;
    pairs that MuJoCo would not collide are filtered (incl. within a class)."""
    def __init__(self, stage, classes, root='/World/collision_groups'):
        self.g = {}; self.inc = {}
        classes = sorted(set(classes))
        for c in classes:
            self.g[c] = UsdPhysics.CollisionGroup.Define(stage, f'{root}/c{c[0]}_{c[1]}')
        self.filtered = []
        for a in classes:
            rel = self.g[a].CreateFilteredGroupsRel()
            for b in classes:
                if not vm.collides(a, b):
                    rel.AddTarget(self.g[b].GetPath()); self.filtered.append((a, b))

    def add(self, cls, prim):
        if cls not in self.inc:
            self.inc[cls] = Usd.CollectionAPI.Apply(self.g[cls].GetPrim(), 'colliders').CreateIncludesRel()
        self.inc[cls].AddTarget(prim.GetPath())


class SceneBuilder:
    def __init__(self, stage, model, data0, tex_files, flip_v=True):
        self.stage = stage; self.m = model; self.d0 = data0; self.flip_v = flip_v
        self.mats = Materials(stage, model, tex_files)
        classes = {(int(model.geom_contype[g]), int(model.geom_conaffinity[g])) for g in range(model.ngeom)
                   if model.geom_contype[g] or model.geom_conaffinity[g]}
        classes.add(vm.TISSUE_CLASS)
        self.groups = CollisionClasses(stage, classes)
        self._phys = {}
        self.colliders = {}   # prim path -> geom name

    def phys_mat(self, mu):
        key = round(float(mu), 4)
        if key not in self._phys:
            self._phys[key] = physics_material(self.stage, f'/World/PhysMats/mu{len(self._phys)}', key)
        return self._phys[key]

    # ------------------------------------------------------------ geoms
    def mesh_prim(self, path, mid, pos, R):
        m = self.m
        va, vn = m.mesh_vertadr[mid], m.mesh_vertnum[mid]; fa, fn = m.mesh_faceadr[mid], m.mesh_facenum[mid]
        V = m.mesh_vert[va:va + vn]; F = m.mesh_face[fa:fa + fn]
        mesh = UsdGeom.Mesh.Define(self.stage, path)
        mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(V, np.float32)))
        mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(fn, 3, np.int32)))
        mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(np.ascontiguousarray(F.reshape(-1), np.int32)))
        mesh.CreateSubdivisionSchemeAttr('none')
        lo, hi = V.min(0), V.max(0); mesh.CreateExtentAttr([Gf.Vec3f(*map(float, lo)), Gf.Vec3f(*map(float, hi))])
        if m.mesh_normalnum[mid] > 0:
            na = m.mesh_normaladr[mid]; N = m.mesh_normal[na:na + m.mesh_normalnum[mid]]
            fnorm = m.mesh_facenormal[fa:fa + fn].reshape(-1)
            mesh.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(N[fnorm], np.float32)))
            mesh.SetNormalsInterpolation('faceVarying')
        if m.mesh_texcoordnum[mid] > 0:
            ta = m.mesh_texcoordadr[mid]; T = m.mesh_texcoord[ta:ta + m.mesh_texcoordnum[mid]].copy()
            if self.flip_v:
                T[:, 1] = 1 - T[:, 1]
            ft = m.mesh_facetexcoord[fa:fa + fn].reshape(-1)
            pv = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.faceVarying)
            pv.Set(Vt.Vec2fArray.FromNumpy(np.ascontiguousarray(T[ft], np.float32)))
        _ops(mesh, pos, R)
        return mesh.GetPrim()

    def geom(self, parent, g, name=None):
        m = self.m
        name = name or (m.geom(g).name or f'g{g}')
        path = f'{parent}/{name}'
        t = int(m.geom_type[g]); s = m.geom_size[g]; pos = m.geom_pos[g]; R = quat_wxyz_to_mat(m.geom_quat[g])
        if t == G.mjGEOM_BOX:
            c = UsdGeom.Cube.Define(self.stage, path); c.CreateSizeAttr(2.0); _ops(c, pos, R, s)
        elif t == G.mjGEOM_SPHERE:
            c = UsdGeom.Sphere.Define(self.stage, path); c.CreateRadiusAttr(float(s[0])); _ops(c, pos, R)
        elif t == G.mjGEOM_CAPSULE:
            c = UsdGeom.Capsule.Define(self.stage, path); c.CreateRadiusAttr(float(s[0])); c.CreateHeightAttr(float(2 * s[1]))
            c.CreateAxisAttr('Z'); _ops(c, pos, R)
        elif t == G.mjGEOM_CYLINDER:
            c = UsdGeom.Cylinder.Define(self.stage, path); c.CreateRadiusAttr(float(s[0])); c.CreateHeightAttr(float(2 * s[1]))
            c.CreateAxisAttr('Z'); _ops(c, pos, R)
        elif t == G.mjGEOM_PLANE:
            c = UsdGeom.Cube.Define(self.stage, path); c.CreateSizeAttr(2.0)
            _ops(c, pos + R @ np.array([0, 0, -.05]), R, (s[0], s[1], .05))
        elif t == G.mjGEOM_MESH:
            c = None; prim = self.mesh_prim(path, int(m.geom_dataid[g]), pos, R)
        else:
            raise ValueError(f'geom type {t}')
        prim = prim if c is None else c.GetPrim()
        self.mats.bind_geom(prim, g)
        ct, ca = int(m.geom_contype[g]), int(m.geom_conaffinity[g])
        if ct or ca:
            UsdPhysics.CollisionAPI.Apply(prim)
            if t == G.mjGEOM_MESH:
                UsdPhysics.MeshCollisionAPI.Apply(prim).CreateApproximationAttr('convexHull')
            self.groups.add((ct, ca), prim)
            bind_physics_material(prim, self.phys_mat(m.geom_friction[g, 0]))
            self.colliders[str(prim.GetPath())] = m.geom(g).name
            if m.geom_group[g] >= 3:
                UsdGeom.Imageable(prim).MakeInvisible()
        return prim

    # ------------------------------------------------------------ world
    SKIP_WORLD = ('lens_occluder', 'meat_skin', 'meat_cut')

    def build_world(self, root='/World'):
        m = self.m
        for g in range(m.ngeom):
            if m.geom_bodyid[g] != 0 or m.geom(g).name in self.SKIP_WORLD:
                continue
            self.geom(root, g)

    LIGHTS = dict(sun=500., fill=150., dome=150.)

    def build_lights(self, **kw):
        """Key (distant, shadows) + soft fill + dome.  Intensities chosen in
        isaac/v2_probe_light.py so the RTX perception image keeps the meat
        colour inside dualcut.vision.meat_points' gate (results/v2_probe_light.json)."""
        from pxr import UsdLux
        L = dict(self.LIGHTS, **kw); self.lights = {}
        d = UsdLux.DistantLight.Define(self.stage, '/World/sun'); d.CreateIntensityAttr(L['sun']); d.CreateAngleAttr(1.5)
        UsdGeom.Xformable(d).AddRotateXYZOp().Set(Gf.Vec3f(-30, 25, 0))
        f = UsdLux.DistantLight.Define(self.stage, '/World/fill'); f.CreateIntensityAttr(L['fill']); f.CreateAngleAttr(4.)
        UsdGeom.Xformable(f).AddRotateXYZOp().Set(Gf.Vec3f(-55, -40, 160))
        UsdLux.ShadowAPI.Apply(f.GetPrim()).CreateShadowEnableAttr(False)
        dome = UsdLux.DomeLight.Define(self.stage, '/World/dome'); dome.CreateIntensityAttr(L['dome'])
        self.lights = {'sun': d, 'fill': f, 'dome': dome}

    # ------------------------------------------------------------ arms
    def build_arm(self, side, root='/World'):
        m, d0 = self.m, self.d0
        bodies = vm.arm_bodies(m, side); pre = side + '_'
        art_path = f'{root}/{side}'
        art = UsdGeom.Xform.Define(self.stage, art_path).GetPrim()
        UsdPhysics.ArticulationRootAPI.Apply(art)
        pa = PhysxSchema.PhysxArticulationAPI.Apply(art)
        pa.CreateEnabledSelfCollisionsAttr(False)
        pa.CreateSolverPositionIterationCountAttr(32); pa.CreateSolverVelocityIterationCountAttr(4)
        pa.CreateSleepThresholdAttr(0.); pa.CreateStabilizationThresholdAttr(0.)
        link_of = {}; n_rev = 0
        for b in bodies:
            name = m.body(b).name[len(pre):]
            link = UsdGeom.Xform.Define(self.stage, f'{art_path}/{name}').GetPrim()
            _ops(link, d0.xpos[b], d0.xmat[b].reshape(3, 3))
            UsdPhysics.RigidBodyAPI.Apply(link)
            prb = PhysxSchema.PhysxRigidBodyAPI.Apply(link)
            prb.CreateLinearDampingAttr(0.); prb.CreateAngularDampingAttr(0.); prb.CreateMaxDepenetrationVelocityAttr(1.0)
            mapi = UsdPhysics.MassAPI.Apply(link)
            mapi.CreateMassAttr(float(m.body_mass[b])); mapi.CreateCenterOfMassAttr(Gf.Vec3f(*map(float, m.body_ipos[b])))
            mapi.CreateDiagonalInertiaAttr(Gf.Vec3f(*map(float, np.maximum(m.body_inertia[b], 1e-9))))
            mapi.CreatePrincipalAxesAttr(_qf(m.body_iquat[b]))
            for g in range(m.ngeom):
                if m.geom_bodyid[g] == b:
                    self.geom(str(link.GetPath()), g, name=(m.geom(g).name or f'g{g}').replace(pre, '') or f'g{g}')
            link_of[b] = link
            parent = int(m.body_parentid[b])
            bpos = m.body_pos[b]; bq = m.body_quat[b]
            jids = [j for j in range(m.njnt) if m.jnt_bodyid[j] == b]
            if parent == 0:
                j = UsdPhysics.FixedJoint.Define(self.stage, f'{art_path}/root_joint')
                j.CreateBody1Rel().SetTargets([link.GetPath()])
                j.CreateLocalPos0Attr(Gf.Vec3f(*map(float, bpos))); j.CreateLocalRot0Attr(_qf(bq))
                j.CreateLocalPos1Attr(Gf.Vec3f(0, 0, 0)); j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))
            elif jids:
                (jid,) = jids
                assert m.jnt_type[jid] == mj.mjtJoint.mjJNT_HINGE and np.allclose(m.jnt_axis[jid], [0, 0, 1]) and np.allclose(m.jnt_pos[jid], 0)
                jn = m.joint(jid).name[len(pre):]
                j = UsdPhysics.RevoluteJoint.Define(self.stage, f'{art_path}/{name}/{jn}')
                j.CreateAxisAttr('Z')
                lo, hi = np.degrees(m.jnt_range[jid])
                j.CreateLowerLimitAttr(float(lo)); j.CreateUpperLimitAttr(float(hi))
                j.CreateBody0Rel().SetTargets([link_of[parent].GetPath()]); j.CreateBody1Rel().SetTargets([link.GetPath()])
                j.CreateLocalPos0Attr(Gf.Vec3f(*map(float, bpos))); j.CreateLocalRot0Attr(_qf(bq))
                j.CreateLocalPos1Attr(Gf.Vec3f(0, 0, 0)); j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))
                a = next(k for k in range(m.nu) if m.actuator_trnid[k, 0] == jid)
                kp = float(m.actuator_gainprm[a, 0]); kv = -float(m.actuator_biasprm[a, 2])
                dof = m.jnt_dofadr[jid]
                drv = UsdPhysics.DriveAPI.Apply(j.GetPrim(), 'angular'); drv.CreateTypeAttr('force')
                drv.CreateStiffnessAttr(kp * np.pi / 180)            # USD angular gains are per degree
                drv.CreateDampingAttr((kv + float(m.dof_damping[dof])) * np.pi / 180)
                drv.CreateMaxForceAttr(float(m.actuator_forcerange[a, 1])); drv.CreateTargetPositionAttr(0.)
                pj = PhysxSchema.PhysxJointAPI.Apply(j.GetPrim())
                pj.CreateArmatureAttr(float(m.dof_armature[dof])); pj.CreateJointFrictionAttr(0.)
                n_rev += 1
            elif name == 'tool':
                # Rigid tool mount; the joint's child frame is the MuJoCo
                # '<side>_wrist' site position (F/T sensor point = flange),
                # with tool-frame orientation.  Incoming joint force of this
                # link = wrist F/T measurement.
                sid = m.site(pre + 'wrist').id
                w_child = m.site_pos[sid].copy()
                bR = quat_wxyz_to_mat(bq)
                j = UsdPhysics.FixedJoint.Define(self.stage, f'{art_path}/{name}/mount')
                j.CreateBody0Rel().SetTargets([link_of[parent].GetPath()]); j.CreateBody1Rel().SetTargets([link.GetPath()])
                j.CreateLocalPos0Attr(Gf.Vec3f(*map(float, bpos + bR @ w_child))); j.CreateLocalRot0Attr(_qf(bq))
                j.CreateLocalPos1Attr(Gf.Vec3f(*map(float, w_child))); j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))
            else:
                j = UsdPhysics.FixedJoint.Define(self.stage, f'{art_path}/{name}/weld')
                j.CreateBody0Rel().SetTargets([link_of[parent].GetPath()]); j.CreateBody1Rel().SetTargets([link.GetPath()])
                j.CreateLocalPos0Attr(Gf.Vec3f(*map(float, bpos))); j.CreateLocalRot0Attr(_qf(bq))
                j.CreateLocalPos1Attr(Gf.Vec3f(0, 0, 0)); j.CreateLocalRot1Attr(Gf.Quatf(1, 0, 0, 0))
        assert n_rev == 7, n_rev
        return art_path

    # ------------------------------------------------------------ tissue
    def build_tissue(self, cfg, tissue, root='/World/tissue', visible=False):
        UsdGeom.Xform.Define(self.stage, root)
        mat = self.phys_mat(cfg.tissue_friction); paths = []
        vis_mat = self.mats.for_rgba([.9, .48, .47, 1])
        for i, p in enumerate(tissue.rest):
            path = f'{root}/node_{i}'
            s = UsdGeom.Sphere.Define(self.stage, path); s.CreateRadiusAttr(float(cfg.fl_node_radius)); _ops(s, p, np.eye(3))
            prim = s.GetPrim()
            mi = float(tissue.node_mass[i])
            UsdPhysics.RigidBodyAPI.Apply(prim)
            prb = PhysxSchema.PhysxRigidBodyAPI.Apply(prim)
            prb.CreateLockedRotAxisAttr(7)                 # translation-only particle (3 slide DOF in MuJoCo)
            prb.CreateLinearDampingAttr(.0005 / mi)        # MuJoCo slide-joint damping .0005 N s/m
            prb.CreateAngularDampingAttr(0.)
            prb.CreateSleepThresholdAttr(0.); prb.CreateStabilizationThresholdAttr(0.)
            prb.CreateMaxDepenetrationVelocityAttr(.5)
            prb.CreateSolverPositionIterationCountAttr(16); prb.CreateSolverVelocityIterationCountAttr(4)
            mapi = UsdPhysics.MassAPI.Apply(prim); mapi.CreateMassAttr(mi)
            mapi.CreateDiagonalInertiaAttr(Gf.Vec3f(1e-8, 1e-8, 1e-8))
            UsdPhysics.CollisionAPI.Apply(prim)
            pc = PhysxSchema.PhysxCollisionAPI.Apply(prim); pc.CreateContactOffsetAttr(.002); pc.CreateRestOffsetAttr(0.)
            self.groups.add(vm.TISSUE_CLASS, prim)
            bind_physics_material(prim, mat)
            self.mats.bind(prim, vis_mat)
            if not visible:
                UsdGeom.Imageable(prim).MakeInvisible()
            paths.append(path)
        return paths


class MeatMesh:
    """Cut-aware chicken render mesh in USD, driven by the physics nodes.

    Uses dualcut.meatrender.MeatRenderer (the MuJoCo renderer's own
    topology/geometry code, on the planning model's pre-allocated meat
    meshes): ``refresh(p)`` rebuilds the split topology when links break and
    evaluates world-space skin/cut vertices (+ normals); here those arrays are
    written to two UsdGeom.Mesh prims every rendered frame (points, normals,
    and on topology change face indices + uv).  Skin -> chicken surface
    material, cut faces -> interior meat material (same textures as MuJoCo).
    """
    def __init__(self, builder, plan_model, tissue, root='/World/meat'):
        from ..meatrender import MeatRenderer, SKIN, CUT
        self.mr = MeatRenderer(plan_model, tissue)
        self.stage = builder.stage; self.flip_v = builder.flip_v
        UsdGeom.Xform.Define(self.stage, root)
        self.mesh = {}
        for key, gname in (('skin', SKIN), ('cut', CUT)):
            mesh = UsdGeom.Mesh.Define(self.stage, f'{root}/{key}')
            mesh.CreateSubdivisionSchemeAttr('none'); mesh.CreateDoubleSidedAttr(True)
            mesh.CreatePointsAttr(); mesh.CreateFaceVertexCountsAttr(); mesh.CreateFaceVertexIndicesAttr()
            mesh.CreateNormalsAttr(); mesh.SetNormalsInterpolation('vertex'); mesh.CreateExtentAttr()
            pv = UsdGeom.PrimvarsAPI(mesh).CreatePrimvar('st', Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex)
            g = plan_model.geom(gname).id
            builder.mats.bind_geom(mesh.GetPrim(), g)
            self.mesh[key] = (mesh, pv)
        self._version = None; self.updates = 0; self.topology_updates = 0

    def update(self, p):
        mr = self.mr
        mr.refresh(p)
        g = mr.last; topo = mr.version != self._version
        for key in ('skin', 'cut'):
            mesh, pv = self.mesh[key]
            v = np.asarray(g[key + '_v'], np.float32); f = np.asarray(g[key + '_f'], np.int32); n = np.asarray(g[key + '_n'], np.float32)
            if len(f) == 0:
                UsdGeom.Imageable(mesh).MakeInvisible(); continue
            UsdGeom.Imageable(mesh).MakeVisible()
            if topo:
                uv = np.array(getattr(mr, key + '_uv'), np.float32)[:len(v)]
                if self.flip_v:
                    uv[:, 1] = 1 - uv[:, 1]
                mesh.GetFaceVertexCountsAttr().Set(Vt.IntArray.FromNumpy(np.full(len(f), 3, np.int32)))
                mesh.GetFaceVertexIndicesAttr().Set(Vt.IntArray.FromNumpy(np.ascontiguousarray(f.reshape(-1))))
                pv.Set(Vt.Vec2fArray.FromNumpy(np.ascontiguousarray(uv)))
            mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(v)))
            mesh.GetNormalsAttr().Set(Vt.Vec3fArray.FromNumpy(np.ascontiguousarray(n)))
            lo, hi = v.min(0), v.max(0)
            mesh.GetExtentAttr().Set([Gf.Vec3f(*map(float, lo)), Gf.Vec3f(*map(float, hi))])
        if topo:
            self._version = mr.version; self.topology_updates += 1
        self.updates += 1
        return g
