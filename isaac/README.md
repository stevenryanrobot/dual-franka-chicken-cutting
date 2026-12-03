# Isaac Sim 5.1.0 backend (port scope A)

Same material model as MuJoCo: every tissue node is a real PhysX rigid body
(sphere, rotation locked via `physxRigidBody:lockedRotAxis=7`); each physics
step `dualcut.isaac.backend.IsaacCuttingSim.step` reads node/knife state,
calls `dualcut.tissue.Tissue.elastic_forces` + `cutting_forces` (imported, not
copied) and applies node forces plus the equal and opposite knife wrench to
the knife link of the right Panda articulation.  The project's own
`dualcut.skills.SkillExecutor`, `dualcut.agent.RulePlanner`,
`dualcut.control.Admittance` and `dualcut.vision` run unchanged on it.

## Run

```bash
cd isaac
./run_isaac.sh stage1_single_panda.py           # -> results/stage1.json
./run_isaac.sh stage2_knife_load.py             # -> results/stage2.json
./run_isaac.sh stage3_tissue_rest.py --dt 0.001; ./run_isaac.sh stage3_tissue_rest.py --dt 0.0005
../.venv/bin/python stage3_compare.py           # -> results/stage3.json
./run_isaac.sh stage4_single_cut.py --dt 0.001; ./run_isaac.sh stage4_single_cut.py --dt 0.0005
../.venv/bin/python stage4_compare.py           # -> results/stage4.json
./run_isaac.sh stage5_dual_arm.py --vision oracle            # -> results/stage5_<tag>.json/csv
./run_isaac.sh stage5_dual_arm.py --vision rgbd --video-camera showcase --spread --video ~/Documents/chicken_cutting/videos/isaac_x.mp4
../.venv/bin/python force_audit.py              # -> results/force_audit.json (wrist vs material force, vs MuJoCo)
./run_isaac.sh stage6_rgbd_safety.py            # -> results/stage6.json + png
bash stage7_run.sh                              # MuJoCo + Isaac on configs/*.json -> results/stage7.json/.md
../.venv/bin/python -m pytest -q tests/         # FK/Jacobian vs MuJoCo (no Isaac needed)
```

Run only one Isaac process at a time (single GPU).  `run_isaac.sh` wraps
`~/isaacsim/python.sh` in `systemd-run --user --scope -p MemoryMax=30G`.

## Environment workaround (this machine)

`~/isaacsim` has torch / psutil / typing_extensions removed from its pip
archives (moved to the `env_isaaclab` conda env), so `isaacsim.core.api`
fails to import.  `run_isaac.sh` prepends a private overlay
`~/Documents/chicken_cutting/workers/cut_w1_pydeps` (symlinks to
env_isaaclab's torch-2.7.0+cu128, psutil, typing_extensions; `pip --target`
coverage and mujoco 4.1.0 so `dualcut.skills` imports).  The shared install
is not modified.  Override with `CUT_W1_PYDEPS=...`.

## Design notes / differences from MuJoCo

* Robot: built directly with USD Physics/PhysX schemas from the same
  Menagerie MJCF (`src/dualcut/isaac/usd_build.py`), because the Isaac MJCF
  importer crashed on these meshes.  Drives: Menagerie gains (kp, kv+joint
  damping, force range, armature 0.1).  Link poses match the MJCF kinematic
  model to <1 um (stage 1).  Gravity/Coriolis compensation through
  `get_gravity_compensation_forces` + `get_coriolis_and_centrifugal_compensation_forces`
  as joint actuation forces (not through the sensor path).
* Wrist F/T: `ArticulationView.get_link_incoming_joint_force()` of the tool
  link; the fixed mount joint's child frame is the wrist flange with tool
  orientation (same site as MuJoCo).  contact = bias - measured (stage 2).
* Velocity for the material model: `velocity_source='displacement'`
  ((x_{n+1}-x_n)/dt of nodes and knife, the velocity PhysX integrated).
  PhysX-reported velocities show a 0.5-1.5 mm/s bias for statically loaded
  articulations / resting contacts (`results/probe_velocity.json`) that does
  fracture work with no motion (`results/stage4_physxvel_dt0.0005.json`).
  `velocity_source='physx'` remains available.
* Collisions: collision groups mirror contype/conaffinity (tissue does not
  touch itself or the blade; pad, board, robot touch tissue).  Runtime
  watchdog: PhysX contact report on robot links (cross-arm, robot/blade vs
  board).  Planner preflight `check_pose` is a kinematic proxy (tool below
  board top, distal links of the two arms < 6 cm), not a full collision query.
* Cameras: RTX `Camera` with rgb + `distance_to_image_plane`; same pose/fovy
  as MuJoCo `top`.  DLSS disabled (`/rtx/post/aa/op=0`); a new physics state
  is rendered 12x before a perception read because RTX output is temporally
  accumulated (`probe/probe_occl_aa0.log`).
* Tissue is drawn with spheres + a per-lobe skin mesh (render only).
