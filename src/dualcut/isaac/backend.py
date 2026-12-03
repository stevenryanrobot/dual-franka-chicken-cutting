"""Isaac Sim 5.1.0 backend for the dual-Franka cutting task (port scope A).

Same material model: every tissue node is a real PhysX rigid body (sphere,
rotation locked).  Each physics step this class reads node and knife state
from PhysX, calls ``dualcut.tissue.Tissue.elastic_forces`` /
``cutting_forces`` and applies the node forces plus the equal and opposite
knife wrench to the knife link of the right Panda articulation.

Duck-typed to what ``dualcut.skills.SkillExecutor`` and ``dualcut.vision``
need (``data.time``, ``data.qpos``, ``left``/``right`` arms, ``step``,
``contact_force``, ``record`` ...), so the *same* skill/controller code runs.

API notes (verified in isaac/stage*_*.py):
  * wrist F/T: ``ArticulationView.get_link_incoming_joint_force()`` row of the
    tool link (fixed mount joint whose child frame sits at the wrist flange,
    tool orientation); rotated to world, static bias subtracted.
  * robot gravity/Coriolis: ``get_gravity_compensation_forces`` +
    ``get_coriolis_and_centrifugal_compensation_forces`` -> joint actuation
    forces (generalized-force path, not the sensor path).
  * knife reaction: ``ArticulationView.apply_forces_and_torques_at_position``.
  * node forces: ``RigidBodyView.apply_forces_and_torques_at_position``.
Must be imported after SimulationApp has started.
"""
import numpy as np

from ..simulation import SimulationError
from ..tissue import Tissue
from .kinematics import quat_wxyz_to_mat
from . import usd_build as ub


def _xyzw_to_R(q):
    x, y, z, w = q
    return quat_wxyz_to_mat([w, x, y, z])


def _tf_displacement_velocity(prev, cur, dt):
    """Linear (frame origin) and angular velocity from two poses (..., 7 xyzw)."""
    out = np.zeros(cur.shape[:-1] + (6,))
    out[..., :3] = (cur[..., :3].astype(float) - prev[..., :3].astype(float)) / dt
    for idx in np.ndindex(cur.shape[:-1]):
        R0 = _xyzw_to_R(prev[idx][3:].astype(float)); R1 = _xyzw_to_R(cur[idx][3:].astype(float))
        D = R1 @ R0.T; c = np.clip((np.trace(D) - 1) / 2, -1, 1); th = np.arccos(c)
        w = np.array([D[2, 1] - D[1, 2], D[0, 2] - D[2, 0], D[1, 0] - D[0, 1]]) / 2
        out[idx][3:] = (w if th < 1e-9 else w * th / np.sin(th)) / dt
    return out


class _Data:
    """Minimal MjData look-alike for SkillExecutor/vision."""
    def __init__(self):
        self.time = 0.0
        self.qpos = np.zeros(14)
        self.qvel = np.zeros(14)
        self.cam_xpos = np.zeros((0, 3)); self.cam_xmat = np.zeros((0, 9))


class _Model:
    """Camera lookup look-alike (model.camera(name).id, model.cam_fovy) so
    dualcut.vision runs unchanged on Isaac camera output + calibration."""
    def __init__(self, names, fovy):
        self._names = list(names); self.cam_fovy = np.asarray(fovy, float)

    def camera(self, name):
        from types import SimpleNamespace
        return SimpleNamespace(id=self._names.index(name))


class IsaacArm:
    def __init__(self, sim, side, art_index, kin, tool_link, com_local):
        self.sim = sim; self.side = side; self.prefix = side + '_'; self.i = art_index
        self.kin = kin; self.tool_link = tool_link; self.com_local = com_local
        self.qidx = np.arange(7) + (0 if side == 'left' else 7)
        self.didx = self.qidx
        self.low, self.high = kin.low, kin.high
        self.target = None

    # --- state from PhysX
    def pose(self):
        tf = self.sim._link_tf[self.i, self.tool_link]
        return tf[:3].astype(float).copy(), _xyzw_to_R(tf[3:].astype(float))

    def tcp_velocity(self):
        """Linear velocity at the TCP and angular velocity (world), from the
        link's COM velocity reported by PhysX: v_tcp = v_com + w x (p_tcp - p_com)."""
        if self.sim.velocity_source == 'displacement':
            vel = self.sim._link_vel_fd[self.i, self.tool_link]
            return vel[:3].copy(), vel[3:].copy()  # already at the link origin (= TCP)
        vel = self.sim._link_vel[self.i, self.tool_link].astype(float)
        p, R = self.pose(); com = p + R @ self.com_local
        return vel[:3] + np.cross(vel[3:], p - com), vel[3:].copy()

    # --- planning on private state (kinematic model of the same MJCF)
    def solve(self, pos, rotation=None, seed=None, max_iter=120, tolerance=.001):
        q0 = self.sim.data.qpos[self.qidx].copy() if seed is None else np.array(seed, float)
        R = (np.diag([-1., -1., 1.]) if self.side == 'left' else np.eye(3)) if rotation is None else rotation
        return self.kin.solve(pos, R, q0, max_iter=max_iter, tolerance=tolerance)

    def command(self, q):
        if not np.all(np.isfinite(q)):
            raise ValueError('Non-finite joint target')
        self.target = np.clip(np.asarray(q, float), self.low, self.high)
        self.sim._targets[self.i] = self.target
        self.sim._targets_dirty = True

    def servo(self, pos, rotation=None):
        q, ok = self.solve(pos, rotation, max_iter=20, tolerance=.00002)
        if ok:
            self.command(q)
        return ok


class IsaacCuttingSim:
    HOME = np.array([0., 0., 0., -1.57079, 0., 1.57079, -.7853])

    def __init__(self, cfg, arms=('left', 'right'), with_tissue=True, cameras=('top',),
                 video_camera=None, video_size=(960, 540), settle=True, init_poses=True, gravity_comp=True,
                 velocity_source='displacement'):
        from isaacsim.core.api import World
        import omni.usd
        import omni.physics.tensors as tensors
        self.cfg = cfg; self.arms_built = tuple(arms); self.with_tissue = with_tissue
        self.gravity_comp = gravity_comp
        # 'physx': velocities reported by PhysX after the solve.
        # 'displacement': (x_{n+1}-x_n)/dt over the step just taken, i.e. the
        #   velocity PhysX actually integrated (semi-implicit Euler v_{n+1}).
        # Evidence (isaac/results/probe_velocity.json): a statically loaded
        # tool with zero displacement reports ~0.7 mm/s from PhysX, resting
        # nodes up to 0.76 mm/s; that bias does fracture work with no motion.
        assert velocity_source in ('physx', 'displacement')
        self.velocity_source = velocity_source
        import carb
        # RTX default here is DLSS (aa/op=3) with temporal accumulation: a
        # changed scene converges over ~20 frames (isaac/probe/probe_occl*.log).
        # Disable AA; perception captures additionally render until converged.
        carb.settings.get_settings().set_int('/rtx/post/aa/op', 0)
        self.world = World(stage_units_in_meters=1.0, physics_dt=cfg.dt, rendering_dt=cfg.dt, backend='numpy', device='cpu')
        pc = self.world.get_physics_context()
        pc.enable_gpu_dynamics(False); pc.set_broadphase_type('MBP'); pc.set_solver_type('TGS')
        pc.enable_ccd(False); pc.enable_stablization(False)
        stage = omni.usd.get_context().get_stage(); self.stage = stage
        mats = ub.MaterialLib(stage); groups = ub.Groups(stage)
        phys_mat = {'tissue': ub.physics_material(stage, '/World/PhysMats/tissue', cfg.tissue_friction),
                    'pad': ub.physics_material(stage, '/World/PhysMats/pad', 1.3)}
        ub.build_env(stage, cfg, mats, groups, phys_mat); ub.build_lights(stage)
        self.tissue = Tissue(cfg)
        self.kin = {}; self.mjcf = {}; self._skins = []
        for side in self.arms_built:
            _, kin, text = ub.build_arm(stage, side, cfg, mats, groups, phys_mat)
            self.kin[side] = kin; self.mjcf[side] = text
        if with_tissue:
            _, self._skins = ub.build_tissue(stage, cfg, self.tissue, mats, groups, phys_mat)
        # contact reporting on robot links for the collision watchdog
        from pxr import PhysxSchema, UsdPhysics
        self._robot_link_paths = []
        for side in self.arms_built:
            for prim in stage.GetPrimAtPath(f'/World/{side}').GetChildren():
                if prim.HasAPI(UsdPhysics.RigidBodyAPI):
                    PhysxSchema.PhysxContactReportAPI.Apply(prim).CreateThresholdAttr(0.)
                    self._robot_link_paths.append(str(prim.GetPath()))
        # cameras
        self.cameras = {}
        for name in cameras:
            self._add_camera(name, (cfg.image_width, cfg.image_height))
        if video_camera:
            names = video_camera.split(',') if isinstance(video_camera, str) else list(video_camera)
            for k, name in enumerate(names):
                self._add_camera(name, video_size, key='video' if len(names) == 1 else f'video{k}')
        self.world.reset()
        self.sim_view = tensors.create_simulation_view('numpy'); self.sim_view.set_subspace_roots('/')
        self.art = None
        if self.arms_built:
            self.art = self.sim_view.create_articulation_view([f'/World/{s}' for s in self.arms_built])
            names = [p.split('/')[-1] for p in self.art.link_paths[0]]
            tool_link = names.index('tool'); self.link_names = names
            self.n_arm = self.art.count; self._all_idx = np.arange(self.n_arm, dtype=np.int32)
            self._targets = np.zeros((self.n_arm, 7), np.float32); self._targets_dirty = False
        self.arm = {}
        for i, side in enumerate(self.arms_built):
            t = ub.TOOLS[side]
            self.arm[side] = IsaacArm(self, side, i, self.kin[side], tool_link, np.array([0, t['offset_y'] / 2, t['tool_len'] / 2]))
        self.left = self.arm.get('left'); self.right = self.arm.get('right')
        if with_tissue:
            self.nodes_view = self.sim_view.create_rigid_body_view('/World/tissue/node_*')
            order = np.array([int(p.split('_')[-1]) for p in self.nodes_view.prim_paths])
            self._node_perm = np.argsort(order)  # view row of node i
            assert np.array_equal(order[self._node_perm], np.arange(self.tissue.n))
            self._node_idx = np.arange(self.tissue.n, dtype=np.int32)
        self.contact_view = None
        self.data = _Data()
        cam_names = [k for k in self.cameras]
        self.model = _Model(cam_names, [self.cameras[k]['fovy'] for k in cam_names])
        self.data.cam_xpos = np.array([self.cameras[k]['pos'] for k in cam_names]).reshape(-1, 3)
        self.data.cam_xmat = np.array([self.cameras[k]['R'].reshape(-1) for k in cam_names]).reshape(-1, 9)
        self.step_hooks = []
        self.rng = np.random.default_rng(cfg.seed)
        self.cut_enabled = False; self.rows = []; self.force_bias = {}; self.torque_bias = {}
        self.peak_force = 0.; self.peak_hold_force = 0.; self.peak_abs_z = 0.; self.physics_samples = 0
        self.max_lateral_error = 0.; self.contact_faults = 0; self.knife_velocity = np.zeros(3)
        self.step_count = 0; self._contacts_cache = None
        self.extra_wrench = None; self._reset_fd = True
        self._refresh()
        if init_poses and self.arms_built:
            self._init_arms(settle)

    # ------------------------------------------------------------- cameras
    def _add_camera(self, name, size, key=None):
        from isaacsim.sensors.camera import Camera
        cp, R, fovy = ub.camera_pose(name, self.cfg)
        w, h = size
        cam = Camera(prim_path=f'/World/cam_{key or name}', resolution=(w, h))
        self.cameras[key or name] = dict(cam=cam, pos=cp, R=R, fovy=fovy, size=size, init=False)

    def _camera_ready(self, key):
        c = self.cameras[key]
        if not c['init']:
            from .kinematics import mat_to_quat_wxyz
            cam = c['cam']; cam.initialize()
            w, h = c['size']; ha = 20.955; f = (ha * h / w) / 2 / np.tan(np.radians(c['fovy']) / 2)
            prim = self.stage.GetPrimAtPath(cam.prim_path)
            prim.GetAttribute('focalLength').Set(float(f)); prim.GetAttribute('horizontalAperture').Set(float(ha))
            prim.GetAttribute('verticalAperture').Set(float(ha * h / w))
            prim.GetAttribute('clippingRange').Set((0.01, 10.0))
            cam.set_world_pose(position=c['pos'], orientation=mat_to_quat_wxyz(c['R']), camera_axes='usd')
            cam.add_distance_to_image_plane_to_frame()
            c['init'] = True
        return c

    PERCEPTION_WARMUP = 12

    def render(self, camera='top', depth=False, warmup=None):
        """RGB (uint8 HxWx3) or z-depth in metres from an Isaac RTX camera.
        world.render() does not advance physics.  A new physics state is
        rendered `warmup` times (default 12 for perception cameras) so the
        temporally accumulated RTX output converges; a second fetch at the
        same physics step (e.g. depth after rgb) reuses that frame.  The first
        frames after Camera.initialize() are empty, so poll (bounded)."""
        c = self._camera_ready(camera)
        w, h = c['size']
        if warmup is None:
            warmup = 0 if c.get('last_step') == self.step_count else (3 if camera.startswith('video') else self.PERCEPTION_WARMUP)
        c['last_step'] = self.step_count
        if self._skins:
            from pxr import Vt
            for mesh, ids in self._skins:
                mesh.GetPointsAttr().Set(Vt.Vec3fArray.FromNumpy(self._np[ids].astype(np.float32)))
        for _ in range(warmup):
            self.world.render()
        for tries in range(200):
            data = c['cam'].get_depth() if depth else c['cam'].get_rgba()
            if data is not None and np.asarray(data).size >= w * h:
                break
            self.world.render()
        else:
            raise RuntimeError(f'camera {camera} produced no frame')
        c['warm_frames'] = c.get('warm_frames', tries)
        if depth:
            return np.asarray(data, dtype=np.float32).reshape(h, w)
        return np.asarray(data)[..., :3].reshape(h, w, 3).astype(np.uint8).copy()

    def camera_info(self, camera='top'):
        c = self.cameras[camera]
        return c['pos'], c['R'], c['fovy']

    # ------------------------------------------------------------- state
    def _refresh(self):
        if self.art is not None:
            self._q = self.art.get_dof_positions().reshape(self.n_arm, -1).astype(float)
            self._qd = self.art.get_dof_velocities().reshape(self.n_arm, -1).astype(float)
            self._link_tf = self.art.get_link_transforms().reshape(self.n_arm, -1, 7).copy()
            self._link_vel = self.art.get_link_velocities().reshape(self.n_arm, -1, 6).copy()
            prev = getattr(self, '_link_tf_prev', None)
            if prev is None or self._reset_fd:
                self._link_vel_fd = np.zeros((self.n_arm, self._link_tf.shape[1], 6))
            else:
                self._link_vel_fd = _tf_displacement_velocity(prev, self._link_tf, self.cfg.dt)
            self._link_tf_prev = self._link_tf.copy()
            self._jf = self.art.get_link_incoming_joint_force().reshape(self.n_arm, -1, 6).copy()
            for side, arm in self.arm.items():
                self.data.qpos[arm.qidx] = self._q[arm.i]; self.data.qvel[arm.qidx] = self._qd[arm.i]
        if self.with_tissue:
            tf = self.nodes_view.get_transforms().reshape(-1, 7)
            vel = self.nodes_view.get_velocities().reshape(-1, 6)
            newp = tf[self._node_perm, :3].astype(float)
            self._nv_physx = vel[self._node_perm, :3].astype(float)
            prev = getattr(self, '_np', None)
            self._nv_fd = np.zeros_like(newp) if (prev is None or self._reset_fd) else (newp - prev) / self.cfg.dt
            self._np = newp
            self._nv = self._nv_physx if self.velocity_source == 'physx' else self._nv_fd
        self._contacts_cache = None; self._reset_fd = False

    def nodes(self):
        return self._np.copy(), self._nv.copy()

    def set_arm_state(self, side, q):
        """Initialization only (before the episode clock starts)."""
        arm = self.arm[side]
        q_all = self.art.get_dof_positions().reshape(self.n_arm, -1).copy(); q_all[arm.i] = q
        self.art.set_dof_positions(q_all.astype(np.float32), self._all_idx)
        self.art.set_dof_velocities(np.zeros_like(q_all, dtype=np.float32), self._all_idx)
        arm.command(q); self._push_targets(); self._reset_fd = True; self._refresh()

    def _push_targets(self):
        if self._targets_dirty:
            self.art.set_dof_position_targets(self._targets.copy(), self._all_idx); self._targets_dirty = False

    def _init_arms(self, settle):
        for side in self.arms_built:
            self.set_arm_state(side, self.HOME)
        for side, (offset, z) in (('left', (-.16, .20)), ('right', (.16, .12))):
            if side not in self.arm:
                continue
            arm = self.arm[side]
            target = np.array([self.cfg.center_x, offset, self.cfg.table_z + z])
            q, ok = arm.solve(target, max_iter=400)
            if not ok:
                raise SimulationError(f'{arm.prefix} initial IK failed')
            self.set_arm_state(side, q)
        if settle:
            self.step_many(.4)
        self.calibrate_bias()
        self.rows = []; self.peak_force = 0.; self.peak_hold_force = 0.; self.peak_abs_z = 0.; self.physics_samples = 0

    def calibrate_bias(self):
        for arm in self.arm.values():
            self.force_bias[arm.prefix] = self.sensor_force_world(arm).copy()
            self.torque_bias[arm.prefix] = self.sensor_torque_world(arm).copy()

    # ------------------------------------------------------------- sensor
    def sensor_raw(self, arm):
        return self._jf[arm.i, arm.tool_link].astype(float)

    def sensor_force_world(self, arm):
        _, R = arm.pose(); return R @ self.sensor_raw(arm)[:3]

    def sensor_torque_world(self, arm):
        _, R = arm.pose(); return R @ self.sensor_raw(arm)[3:]

    def contact_force(self, arm, noise=True):
        """External force on the tool (world frame) = bias - measured joint
        force; sign verified with known loads in isaac/stage2_knife_load.py."""
        f = self.force_bias.get(arm.prefix, np.zeros(3)) - self.sensor_force_world(arm)
        if noise and self.cfg.force_noise:
            f = f + self.rng.normal(0, self.cfg.force_noise, 3)
        return f

    def contact_torque(self, arm):
        return self.torque_bias.get(arm.prefix, np.zeros(3)) - self.sensor_torque_world(arm)

    # ------------------------------------------------------------- step
    def step(self, extra_force=None):
        c = self.cfg
        if self.with_tissue:
            p, v = self._np, self._nv
            forces = self.tissue.elastic_forces(p, v)
            if self.right is not None:
                kp, kR = self.right.pose(); kv, kw = self.right.tcp_velocity()
                self.knife_velocity = kv
                cut, kf = self.tissue.cutting_forces(p, v, kp, kv, kR, c.dt, self.cut_enabled, kw)
            else:
                cut = np.zeros_like(p); kf = np.zeros(3)
            nf = forces + cut
            F = np.zeros((self.tissue.n, 3), np.float32); F[self._node_perm] = nf
            self.nodes_view.apply_forces_and_torques_at_position(F, None, None, self._node_idx, True)
        else:
            kf = np.zeros(3)
        if self.art is not None:
            Fl = np.zeros((self.n_arm, self.art.max_links, 3), np.float32)
            Tl = np.zeros_like(Fl); Pl = np.zeros_like(Fl)
            if self.right is not None:
                i, L = self.right.i, self.right.tool_link
                Pl[i, L] = self.right.pose()[0]
                Fl[i, L] += kf  # knife reaction acts at the TCP (edge centre)
                if self.with_tissue:
                    Tl[i, L] += self.tissue.last_knife_torque
                if extra_force is not None:
                    Fl[i, L] += np.asarray(extra_force, np.float32)
            if self.extra_wrench is not None:
                # test load: (side, force, torque, world application point);
                # expressed about the TCP reference point used for that link
                side, f, t, pt = self.extra_wrench; a = self.arm[side]; ref = a.pose()[0]
                Pl[a.i, a.tool_link] = ref
                Fl[a.i, a.tool_link] += f; Tl[a.i, a.tool_link] += np.asarray(t) + np.cross(np.asarray(pt) - ref, f)
            if np.any(Fl) or np.any(Tl):
                self.art.apply_forces_and_torques_at_position(Fl, Tl, Pl, self._all_idx, True)
            if self.gravity_comp:
                g = self.art.get_gravity_compensation_forces().reshape(self.n_arm, -1)
                cc = self.art.get_coriolis_and_centrifugal_compensation_forces().reshape(self.n_arm, -1)
                self.art.set_dof_actuation_forces((g + cc).astype(np.float32), self._all_idx)
            self._push_targets()
        self.world.step(render=False)
        self.step_count += 1; self.data.time += c.dt
        self._refresh()
        for hook in self.step_hooks:
            hook(self)
        if self.force_bias and self.right is not None:
            force = self.contact_force(self.right, False)
            self.peak_force = max(self.peak_force, float(np.linalg.norm(force)))
            self.peak_abs_z = max(self.peak_abs_z, abs(float(force[2])))
            if self.left is not None:
                self.peak_hold_force = max(self.peak_hold_force, float(np.linalg.norm(self.contact_force(self.left, False))))
            self.physics_samples += 1
        if self.art is not None and (not np.all(np.isfinite(self._q)) or not np.all(np.isfinite(self._qd))):
            raise SimulationError('NONFINITE_STATE')
        if self.with_tissue:
            if not np.all(np.isfinite(self._np)):
                raise SimulationError('NONFINITE_STATE')
            if np.max(np.abs(self._nv)) > 10:
                raise SimulationError('TISSUE_UNSTABLE')

    def step_many(self, seconds, extra_force=None):
        for _ in range(round(seconds / self.cfg.dt)):
            self.step(extra_force)

    # ------------------------------------------------------------- safety
    def forbidden_contacts(self, data=None):
        """Real PhysX contact events: robot-robot across arms, any robot link
        (incl. blade/pad) against the cutting board.  Uses the contact report
        of the last physics step."""
        if self._contacts_cache is not None:
            return self._contacts_cache
        from omni.physx import get_physx_simulation_interface
        from pxr import PhysicsSchemaTools
        headers, data_ = get_physx_simulation_interface().get_contact_report()
        bad = []
        for h in headers:
            a0 = str(PhysicsSchemaTools.intToSdfPath(h.actor0)); a1 = str(PhysicsSchemaTools.intToSdfPath(h.actor1))
            c0 = str(PhysicsSchemaTools.intToSdfPath(h.collider0)); c1 = str(PhysicsSchemaTools.intToSdfPath(h.collider1))
            pen = [data_[k].separation for k in range(h.contact_data_offset, h.contact_data_offset + h.num_contact_data)]
            if not pen or min(pen) >= 0:
                continue
            arm0 = a0.split('/')[2] if a0.startswith('/World/left') or a0.startswith('/World/right') else None
            arm1 = a1.split('/')[2] if a1.startswith('/World/left') or a1.startswith('/World/right') else None
            board = '/World/board' in (c0, c1)
            if (arm0 and arm1 and arm0 != arm1) or ((arm0 or arm1) and board):
                bad.append((c0, c1, float(min(pen))))
        self._contacts_cache = bad
        return bad

    def check_pose(self, arm, q):
        """Kinematic proxy preflight (Isaac has no side-effect-free query of a
        hypothetical configuration here): tool below board top, or the two
        arms' distal links closer than 6 cm.  Runtime PhysX contacts are the
        authoritative watchdog (forbidden_contacts)."""
        bad = []
        poses = arm.kin.link_poses(q)
        p, R = poses['tool']
        if arm.side == 'right':
            pts = [p + R @ np.array([sx * self.cfg.knife_half_length, 0, 0]) for sx in (-1, 1)]
        else:
            pts = [p + R @ np.array([sx * .07, sy * .02, 0]) for sx in (-1, 1) for sy in (-1, 1)]
        if min(pt[2] for pt in pts) < self.cfg.table_z - .001:
            bad.append(('tool', 'board', float(min(pt[2] for pt in pts) - self.cfg.table_z)))
        other = self.left if arm is self.right else self.right
        if other is not None:
            op = other.kin.link_poses(self.data.qpos[other.qidx])
            for la in ('link5', 'link6', 'link7', 'hand'):
                for lb in ('link5', 'link6', 'link7', 'hand'):
                    if np.linalg.norm(poses[la][0] - op[lb][0]) < .06:
                        bad.append((arm.prefix + la, other.prefix + lb, float(np.linalg.norm(poses[la][0] - op[lb][0]))))
        return bad

    # ------------------------------------------------------------- logging
    def record(self, phase):
        kp, _ = self.right.pose(); lp, _ = self.left.pose() if self.left else (np.zeros(3), None)
        p, _ = self.nodes()
        fr = self.contact_force(self.right, False); fl = self.contact_force(self.left, False) if self.left else np.zeros(3)
        row = {'t': float(self.data.time), 'phase': phase, 'knife_x': kp[0], 'knife_y': kp[1], 'knife_z': kp[2],
               'pad_z': lp[2], 'force_z': fr[2], 'hold_force_z': fl[2],
               'force_norm': float(np.linalg.norm(fr)), 'hold_force_norm': float(np.linalg.norm(fl)),
               'material_force_z': self.tissue.last_knife_force[2],
               'fracture_power': self.tissue.last_power, 'broken_fraction': self.tissue.broken_fraction,
               'damage_mean': float(self.tissue.damage.mean()), 'tissue_x': float(p[:, 0].mean()), 'tissue_y': float(p[:, 1].mean()),
               # full vectors for force audits (extra columns vs MuJoCo CSV)
               'force_x': fr[0], 'force_y': fr[1], 'hold_force_x': fl[0], 'hold_force_y': fl[1],
               'material_force_x': self.tissue.last_knife_force[0], 'material_force_y': self.tissue.last_knife_force[1],
               'material_force_norm': float(np.linalg.norm(self.tissue.last_knife_force)),
               'knife_torque_norm': float(np.linalg.norm(self.contact_torque(self.right)))}
        self.rows.append(row); return row

    def close(self):
        pass
