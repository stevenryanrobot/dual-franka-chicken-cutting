"""Isaac Sim 5.1.0 backend, v2 models: knife_6 on the A50 bracket + press
plate + wood board (dualcut.tools) and the tet-link chicken breast
(dualcut.fillet_tissue.FilletTissue, imported -- the same material model).

Port scope A, as in round 1 (backend.py):
  * every tissue node is a real PhysX rigid body (sphere r = cfg.fl_node_radius,
    rotation locked, mass = tissue.node_mass[i]); each physics step
    FilletTissue.elastic_forces + cutting_forces are evaluated on the PhysX
    node/knife state and applied to the nodes, with the equal and opposite
    knife force (at the TCP) + torque (last_knife_torque) applied to the
    knife link of the right Panda articulation;
  * velocities for the material model = displacement over the last step
    ((x_{n+1}-x_n)/dt, see docs/ISAAC_PORT.md);
  * wrist F/T = incoming joint force of the tool link (fixed mount joint
    whose child frame is the MuJoCo '<side>_wrist' site), contact =
    bias - measured.

New in v2: the scene is generated from the compiled MuJoCo v2 scene
(mjc2usd), and an arms-only copy of that MuJoCo model is the *planning
model*: ``sim.model`` / ``sim.data`` are a real MjModel / MjData whose qpos,
qvel, ctrl and time mirror the Isaac articulation every step (never
integrated by MuJoCo).  So ``dualcut.control.Arm`` (IK on private plan_data),
``dualcut.skills.SkillExecutor`` (incl. its bumpless move() that plans from
data.ctrl with mj_forward on plan_data) and ``dualcut.vision`` (camera
calibration from model/data) run unchanged.
Must be imported after SimulationApp has started.
"""
from types import SimpleNamespace

import numpy as np
import mujoco as mj

from ..control import Arm
from ..fillet_tissue import FilletTissue
from ..simulation import Simulation, SimulationError
from .backend import _tf_displacement_velocity, _xyzw_to_R
from .kinematics import mat_to_quat_wxyz
from . import v2_model as vm


class IsaacArmV2(Arm):
    """dualcut.control.Arm on the planning model (IK/Jacobian/limits) whose
    pose/velocity come from PhysX and whose commands go to the PhysX joint
    drives."""
    def __init__(self, sim, side, art_index, tool_link, model, mirror):
        super().__init__(model, mirror, side + '_')
        self.sim = sim; self.side = side; self.i = art_index; self.tool_link = tool_link

    def pose(self):
        tf = self.sim._link_tf[self.i, self.tool_link]
        return tf[:3].astype(float).copy(), _xyzw_to_R(tf[3:].astype(float))

    def tcp_velocity(self):
        if self.sim.velocity_source == 'displacement':
            v = self.sim._link_vel_fd[self.i, self.tool_link]
            return v[:3].copy(), v[3:].copy()            # at the link origin = TCP
        v = self.sim._link_vel[self.i, self.tool_link].astype(float)
        p, R = self.pose(); com = p + R @ self.model.body_ipos[self.body]
        return v[:3] + np.cross(v[3:], p - com), v[3:].copy()

    def command(self, q):
        if not np.all(np.isfinite(q)):
            raise ValueError('Non-finite joint target')
        q = np.clip(np.asarray(q, float), self.low, self.high)
        self.data.ctrl[self.aidx] = q
        self.sim._targets[self.i] = q; self.sim._targets_dirty = True


class IsaacV2Sim:
    HOME = np.array([0., 0., 0., -1.57079, 0., 1.57079, -.7853])
    PERCEPTION_WARMUP = 12

    def __init__(self, cfg, cameras=('top',), video_cameras=(), video_size=(640, 400), settle=True,
                 velocity_source='displacement', render_meat=None, show_nodes=False):
        if cfg.tissue_model != 'fillet' or cfg.knife_model != 'knife6':
            raise ValueError('IsaacV2Sim needs tissue_model=fillet, knife_model=knife6')
        from isaacsim.core.api import World
        import omni.usd, carb
        import omni.physics.tensors as tensors
        from pxr import PhysxSchema, UsdPhysics
        from . import mjc2usd
        self.cfg = cfg; self.velocity_source = velocity_source
        assert velocity_source in ('physx', 'displacement')
        carb.settings.get_settings().set_int('/rtx/post/aa/op', 0)   # see backend.py (temporal AA)
        self.world = World(stage_units_in_meters=1.0, physics_dt=cfg.dt, rendering_dt=cfg.dt, backend='numpy', device='cpu')
        pc = self.world.get_physics_context()
        pc.enable_gpu_dynamics(False); pc.set_broadphase_type('MBP'); pc.set_solver_type('TGS')
        pc.enable_ccd(False); pc.enable_stablization(False)
        stage = omni.usd.get_context().get_stage(); self.stage = stage
        # ---- models
        self.tissue = FilletTissue(cfg)
        self.model, self.data, root = vm.planning_model(cfg, self.tissue)
        self.builder = b = mjc2usd.SceneBuilder(stage, self.model, self.data, vm.texture_files(root))
        b.build_world(); b.build_lights()
        for side in ('left', 'right'):
            b.build_arm(side)
        b.build_tissue(cfg, self.tissue, visible=show_nodes)
        render_meat = bool(cameras or video_cameras) if render_meat is None else render_meat
        self.meat = mjc2usd.MeatMesh(b, self.model, self.tissue) if render_meat else None
        self._meat_step = -1
        self._robot_link_paths = []
        for side in ('left', 'right'):
            for prim in stage.GetPrimAtPath(f'/World/{side}').GetChildren():
                if prim.HasAPI(UsdPhysics.RigidBodyAPI):
                    PhysxSchema.PhysxContactReportAPI.Apply(prim).CreateThresholdAttr(0.)
                    self._robot_link_paths.append(str(prim.GetPath()))
        # ---- cameras (perception camera pose/fovy = MuJoCo calibration)
        self.cameras = {}
        for name in cameras:
            cid = self.model.camera(name).id
            self._add_camera(name, self.data.cam_xpos[cid].copy(), self.data.cam_xmat[cid].reshape(3, 3).copy(),
                             float(self.model.cam_fovy[cid]), (cfg.image_width, cfg.image_height))
        vc = vm.video_cameras(cfg)
        for name in video_cameras:
            pos, look, fovy = vc[name]
            self._add_camera(name, pos, vm.look_at(pos, look), fovy, video_size)
        self.world.reset()
        self.sim_view = tensors.create_simulation_view('numpy'); self.sim_view.set_subspace_roots('/')
        self.art = self.sim_view.create_articulation_view(['/World/left', '/World/right'])
        self.link_names = [p.split('/')[-1] for p in self.art.link_paths[0]]
        self.dof_names = [p.split('/')[-1] for p in self.art.dof_paths[0]]
        assert self.dof_names == [f'joint{i}' for i in range(1, 8)], self.dof_names
        tool_link = self.link_names.index('tool')
        self.n_arm = self.art.count; self._all_idx = np.arange(self.n_arm, dtype=np.int32)
        self._targets = np.zeros((self.n_arm, 7), np.float32); self._targets_dirty = False
        self.left = IsaacArmV2(self, 'left', 0, tool_link, self.model, self.data)
        self.right = IsaacArmV2(self, 'right', 1, tool_link, self.model, self.data)
        self.arm = {'left': self.left, 'right': self.right}
        self.nodes_view = self.sim_view.create_rigid_body_view('/World/tissue/node_*')
        order = np.array([int(p.split('_')[-1]) for p in self.nodes_view.prim_paths])
        self._node_perm = np.argsort(order)
        assert np.array_equal(order[self._node_perm], np.arange(self.tissue.n))
        self._node_idx = np.arange(self.tissue.n, dtype=np.int32)
        self._plan_proxy = SimpleNamespace(model=self.model)
        self.step_hooks = []
        self.rng = np.random.default_rng(cfg.seed)
        self.cut_enabled = False; self.rows = []; self.force_bias = {}; self.torque_bias = {}
        self.peak_force = 0.; self.peak_hold_force = 0.; self.peak_abs_z = 0.; self.physics_samples = 0
        self.max_lateral_error = 0.; self.contact_faults = 0; self.knife_velocity = np.zeros(3)
        self.step_count = 0; self._contacts_cache = None; self.extra_wrench = None; self.node_extra_force = None
        self._reset_fd = True; self.data.time = 0.
        self._refresh()
        self._init_arms(settle)

    # ------------------------------------------------------------- cameras
    def _add_camera(self, key, pos, R, fovy, size):
        from isaacsim.sensors.camera import Camera
        w, h = size
        cam = Camera(prim_path=f'/World/cam_{key}', resolution=(w, h))
        self.cameras[key] = dict(cam=cam, pos=np.asarray(pos, float), R=np.asarray(R, float), fovy=float(fovy), size=size, init=False)

    def _camera_ready(self, key):
        c = self.cameras[key]
        if not c['init']:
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

    def update_meat(self):
        if self.meat is not None and self._meat_step != self.step_count:
            self.meat.update(self._np); self._meat_step = self.step_count

    def render(self, camera='top', depth=False, warmup=None):
        """RGB uint8 or z-depth (m) from an Isaac RTX camera (see backend.py
        for the warm-up rationale); the meat mesh is refreshed first."""
        c = self._camera_ready(camera); w, h = c['size']
        self.update_meat()
        if warmup is None:
            warmup = 0 if c.get('last_step') == self.step_count else (3 if camera.startswith('v2_') else self.PERCEPTION_WARMUP)
        c['last_step'] = self.step_count
        for _ in range(warmup):
            self.world.render()
        for tries in range(200):
            data = c['cam'].get_depth() if depth else c['cam'].get_rgba()
            if data is not None and np.asarray(data).size >= w * h:
                break
            self.world.render()
        else:
            raise RuntimeError(f'camera {camera} produced no frame')
        if depth:
            return np.asarray(data, dtype=np.float32).reshape(h, w)
        return np.asarray(data)[..., :3].reshape(h, w, 3).astype(np.uint8).copy()

    def render_many(self, names, warmup=3):
        """Render several (video) cameras of the same physics state with one
        shared warm-up."""
        self.update_meat()
        for n in names:
            self._camera_ready(n)
        for _ in range(warmup):
            self.world.render()
        out = []
        for n in names:
            self.cameras[n]['last_step'] = self.step_count
            out.append(self.render(n, warmup=0))
        return out

    # ------------------------------------------------------------- state
    def _refresh(self):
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
        for arm in (getattr(self, 'left', None), getattr(self, 'right', None)):
            if arm is not None:
                self.data.qpos[arm.qidx] = self._q[arm.i]; self.data.qvel[arm.didx] = self._qd[arm.i]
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
        """Same initial poses as dualcut.simulation.Simulation.reset."""
        for side in ('left', 'right'):
            self.set_arm_state(side, self.HOME)
        for arm, offset, z in ((self.left, -.16, .20), (self.right, .16, .12)):
            target = np.array([self.cfg.center_x, offset, self.cfg.table_z + z])
            q, ok = arm.solve(target, max_iter=400)
            if not ok:
                raise SimulationError(f'{arm.prefix} initial IK failed')
            self.set_arm_state(arm.side, q)
        if settle:
            self.step_many(.4)
        self.calibrate_bias()
        self.rows = []; self.peak_force = 0.; self.peak_hold_force = 0.; self.peak_abs_z = 0.; self.physics_samples = 0

    def calibrate_bias(self):
        for arm in (self.left, self.right):
            self.force_bias[arm.prefix] = self.sensor_force_world(arm).copy()
            self.torque_bias[arm.prefix] = self.sensor_torque_world(arm).copy()

    # ------------------------------------------------------------- sensor
    def sensor_raw(self, arm):
        return self._jf[arm.i, arm.tool_link].astype(float)

    def sensor_force_world(self, arm):
        return arm.pose()[1] @ self.sensor_raw(arm)[:3]

    def sensor_torque_world(self, arm):
        return arm.pose()[1] @ self.sensor_raw(arm)[3:]

    def contact_force(self, arm, noise=True):
        f = self.force_bias.get(arm.prefix, np.zeros(3)) - self.sensor_force_world(arm)
        if noise and self.cfg.force_noise:
            f = f + self.rng.normal(0, self.cfg.force_noise, 3)
        return f

    def contact_torque(self, arm):
        return self.torque_bias.get(arm.prefix, np.zeros(3)) - self.sensor_torque_world(arm)

    # ------------------------------------------------------------- step
    def step(self, extra_force=None):
        c = self.cfg
        p, v = self._np, self._nv
        forces = self.tissue.elastic_forces(p, v)
        kp, kR = self.right.pose(); kv, kw = self.right.tcp_velocity()
        self.knife_velocity = kv
        cut, kf = self.tissue.cutting_forces(p, v, kp, kv, kR, c.dt, self.cut_enabled, kw)
        nf = forces + cut
        if self.node_extra_force is not None:
            nf = nf + self.node_extra_force
        self.apply_disturbances(nf)
        F = np.zeros((self.tissue.n, 3), np.float32); F[self._node_perm] = nf
        self.nodes_view.apply_forces_and_torques_at_position(F, None, None, self._node_idx, True)
        Fl = np.zeros((self.n_arm, self.art.max_links, 3), np.float32); Tl = np.zeros_like(Fl); Pl = np.zeros_like(Fl)
        i, L = self.right.i, self.right.tool_link
        Pl[i, L] = kp
        Fl[i, L] += kf                                   # knife reaction at the TCP
        Tl[i, L] += self.tissue.last_knife_torque
        if extra_force is not None:
            Fl[i, L] += np.asarray(extra_force, np.float32)
        if self.window(c.dist_knife_push_start, c.dist_knife_push_duration):
            Fl[i, L, 2] -= c.dist_knife_push_force
        if self.extra_wrench is not None:
            # test load: (side, force, torque, world point), about the TCP
            side, f, t, pt = self.extra_wrench; a = self.arm[side]; ref = a.pose()[0]
            Pl[a.i, a.tool_link] = ref
            Fl[a.i, a.tool_link] += f; Tl[a.i, a.tool_link] += np.asarray(t) + np.cross(np.asarray(pt) - ref, f)
        self.art.apply_forces_and_torques_at_position(Fl, Tl, Pl, self._all_idx, True)
        g = self.art.get_gravity_compensation_forces().reshape(self.n_arm, -1)
        cc = self.art.get_coriolis_and_centrifugal_compensation_forces().reshape(self.n_arm, -1)
        self.art.set_dof_actuation_forces((g + cc).astype(np.float32), self._all_idx)
        self._push_targets()
        self.world.step(render=False)
        self.step_count += 1; self.data.time += c.dt
        self._refresh()
        for hook in self.step_hooks:
            hook(self)
        if self.force_bias:
            force = self.contact_force(self.right, False); hold = self.contact_force(self.left, False)
            self.peak_force = max(self.peak_force, float(np.linalg.norm(force)))
            self.peak_abs_z = max(self.peak_abs_z, abs(float(force[2])))
            self.peak_hold_force = max(self.peak_hold_force, float(np.linalg.norm(hold)))
            self.physics_samples += 1
            # physics-step collision watchdog (as Simulation.step)
            if self.forbidden_contacts():
                self.contact_faults += 1
                raise SimulationError('FORBIDDEN_CONTACT: physics-step collision watchdog')
        if not np.all(np.isfinite(self._q)) or not np.all(np.isfinite(self._qd)) or not np.all(np.isfinite(self._np)):
            raise SimulationError('NONFINITE_STATE')
        if np.max(np.abs(v)) > 10:
            raise SimulationError('TISSUE_UNSTABLE')

    def window(self, start, duration):
        return start > 0 and start <= self.data.time < start + duration

    def apply_disturbances(self, nf):
        """Declared test disturbances (all off by default): push = lateral
        force on the whole tissue (+y), as Simulation.apply_disturbances.
        The lens-occluder (rendering) disturbance is not ported."""
        c = self.cfg
        if self.window(c.dist_push_start, c.dist_push_duration):
            nf[:, 1] += c.dist_push_force / self.tissue.n

    def step_many(self, seconds, extra_force=None):
        for _ in range(round(seconds / self.cfg.dt)):
            self.step(extra_force)

    # ------------------------------------------------------------- safety
    def forbidden_contacts(self, data=None):
        """data=None: real PhysX contact report of the last physics step
        (cross-arm robot contacts; any robot/tool collider vs the board).
        data=MjData: planning-model contacts (same rule as MuJoCo)."""
        if data is not None:
            return Simulation.forbidden_contacts(self._plan_proxy, data)
        if self._contacts_cache is not None:
            return self._contacts_cache
        from omni.physx import get_physx_simulation_interface
        from pxr import PhysicsSchemaTools
        headers, cdata = get_physx_simulation_interface().get_contact_report()
        bad = []
        for h in headers:
            a0 = str(PhysicsSchemaTools.intToSdfPath(h.actor0)); a1 = str(PhysicsSchemaTools.intToSdfPath(h.actor1))
            c0 = str(PhysicsSchemaTools.intToSdfPath(h.collider0)); c1 = str(PhysicsSchemaTools.intToSdfPath(h.collider1))
            sep = [cdata[k].separation for k in range(h.contact_data_offset, h.contact_data_offset + h.num_contact_data)]
            if not sep or min(sep) >= 0:
                continue
            arm0 = a0.split('/')[2] if a0.startswith(('/World/left', '/World/right')) else None
            arm1 = a1.split('/')[2] if a1.startswith(('/World/left', '/World/right')) else None
            board = '/World/board' in (c0, c1)
            if (arm0 and arm1 and arm0 != arm1) or ((arm0 or arm1) and board):
                bad.append((c0, c1, float(min(sep))))
        self._contacts_cache = bad
        return bad

    def check_pose(self, arm, q):
        """Planning preflight on private data, identical to MuJoCo
        Simulation.check_pose (full collision query of the planning model)."""
        d = arm.plan_data; d.qpos[:] = self.data.qpos; d.qpos[arm.qidx] = q; mj.mj_forward(self.model, d)
        return self.forbidden_contacts(d)

    # ------------------------------------------------------------- logging
    def record(self, phase):
        kp, kR = self.right.pose(); lp, _ = self.left.pose(); p, _ = self.nodes()
        self.tissue.update_progress(p, kp, kR)
        fr = self.contact_force(self.right, False); fl = self.contact_force(self.left, False)
        lf = self.tissue.last_knife_force
        row = {'t': float(self.data.time), 'phase': phase, 'knife_x': kp[0], 'knife_y': kp[1], 'knife_z': kp[2],
               'pad_z': lp[2], 'force_z': fr[2], 'hold_force_z': fl[2],
               'force_norm': float(np.linalg.norm(fr)), 'hold_force_norm': float(np.linalg.norm(fl)),
               'material_force_z': lf[2], 'fracture_power': self.tissue.last_power, 'broken_fraction': self.tissue.broken_fraction,
               'damage_mean': float(self.tissue.damage.mean()), 'tissue_x': float(p[:, 0].mean()), 'tissue_y': float(p[:, 1].mean()),
               # extra columns (vs MuJoCo CSV) for audits
               'force_x': fr[0], 'force_y': fr[1], 'hold_force_x': fl[0], 'hold_force_y': fl[1],
               'material_force_x': lf[0], 'material_force_y': lf[1], 'material_force_norm': float(np.linalg.norm(lf)),
               'knife_torque_norm': float(np.linalg.norm(self.contact_torque(self.right))),
               'separated': int(self.tissue.separated), 'fracture_work': self.tissue.fracture_work}
        self.rows.append(row); return row

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
