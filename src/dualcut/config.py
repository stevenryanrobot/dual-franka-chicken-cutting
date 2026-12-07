from dataclasses import dataclass, asdict, fields
from pathlib import Path
import hashlib
import json
import math

ROOT = Path(__file__).resolve().parents[2]
FILLET_MESHES = ('fillet_v1','fillet_s1','fillet_s2','fillet_s3')

@dataclass
class Config:
    # Physics step. None -> per model: fillet 0.5 ms (at 1 ms the process zone
    # is too stiff for explicit integration, see STATUS_v2), legacy box 1 ms.
    dt: float = None
    control_hz: int = 100
    camera_hz: int = 10
    nx: int = 7
    ny_half: int = 3
    nz: int = 3
    length: float = 0.12
    width: float = 0.08
    height: float = 0.03
    mass: float = 0.20
    node_radius: float = 0.0035
    spring_k: float = 65.0
    spring_c: float = 0.08
    seam_k: float = 100.0
    fracture_gc: float = 12.0
    process_length: float = 0.006
    cut_band: float = 0.008
    seam_tolerance: float = 0.005
    slice_factor: float = 0.15
    process_stiffness: float = 1000.0
    table_z: float = 0.12
    center_x: float = 0.45
    center_y: float = 0.0
    tissue_friction: float = 0.8
    knife_half_length: float = 0.085
    target_force: float = 2.0
    hold_force: float = 1.0
    force_gain: float = 0.004
    hold_gain: float = 0.006
    feed_limit: float = 0.008
    retract_limit: float = 0.004
    max_force: float = 12.0
    max_hold_force: float = 12.0
    filter_tau: float = 0.04
    saw_amplitude: float = 0.006
    saw_hz: float = 1.0
    cut_timeout: float = 30.0
    cut_bottom_clearance: float = 0.0005  # fillet: knife edge stops this far above the board (box legacy: fixed 2 mm)
    max_episode_time: float = 120.0
    max_agent_steps: int = 24
    max_recoveries: int = 2
    max_lateral_error: float = 0.008
    verify_probe_force: float = 3.0
    verify_probe_distance: float = 0.010
    verify_follow_ratio: float = 0.03
    recover_observe_attempts: int = 6
    # Disturbance injection (sim-time windows; start <= 0 disables).
    dist_occlusion_start: float = 0.0
    dist_occlusion_duration: float = 0.0
    dist_push_start: float = 0.0
    dist_push_duration: float = 0.0
    dist_push_force: float = 0.0
    # >0: displacement-bounded ("hand") push instead of a constant force: the meat's node-mean is driven
    # +y by this distance over dist_push_duration along a minimum-jerk profile (PD on simulator state, the
    # scene's own actuator - not a method input), total force capped at dist_push_force. 0 = constant force (v2).
    dist_push_distance: float = 0.0
    dist_knife_push_start: float = 0.0
    dist_knife_push_duration: float = 0.0
    dist_knife_push_force: float = 0.0
    image_width: int = 640
    image_height: int = 480
    seed: int = 0
    position_jitter: float = 0.0
    tissue_yaw: float = 0.0
    yaw_jitter: float = 0.0
    align_yaw: int = 1
    force_noise: float = 0.0
    # Model selection (strings). 'box' = legacy first-round models.
    tissue_model: str = 'fillet'
    # Fillet (path A) tissue parameters: ALL SYNTHETIC, not chicken-calibrated.
    fl_density: float = 1050.0      # kg/m^3
    fl_node_radius: float = 0.003   # contact sphere radius of each node (board/pad)
    fl_k: float = 25.0              # link stiffness across fibre (N/m)
    fl_k_ratio: float = 2.0         # along-fibre / across-fibre stiffness
    fl_c: float = 0.01              # link damping (N s/m)
    fl_bulk: float = 3000.0         # tet volume-preservation modulus (Pa)
    fl_gc: float = 15.0             # fracture energy per area, links across fibre (J/m^2)
    fl_gc_ratio: float = 3.0        # along-fibre / across-fibre fracture energy
    fl_band: float = 0.004          # process-zone ramp length b ahead of the edge (m)
    fl_contact_k: float = 200.0     # blade side-face penalty (N/m)
    fl_contact_c: float = 0.02      # blade side-face damping (N s/m)
    fl_contact_margin: float = 0.0015
    fl_blade_mu: float = 0.1        # blade face friction (regularized)
    fl_fiber_fan: float = 0.25      # fibre fan-out across the width
    fl_sep_mass_fraction: float = 0.15
    fl_cam_x: float = 0.66         # perception camera position (fillet scenes)
    fl_cam_y: float = 0.12
    fl_cam_z: float = 0.70
    fl_process_stab: float = 1.5   # numerical: process-zone stiffness cap, sum(k w^2) dt^2/m <= this (omega*dt <= 1.22)
    fl_verify_min_kerf: float = 0.0025  # vision_probe: open kerf required in every segment (chosen on tuning seeds 1000-1002: through-cut >=4.8 mm, hinged/partial <=1.2 mm)
    fl_pad_offset: float = 0.040    # support pad centre distance from the cut line (fillet)
    # v4 A1 vision_probe motion (fillet). Only fl_probe_drag differs from the v3 frozen probe.
    # v4 A1: fillet probe drag 20 mm (v3: verify_probe_distance 10 mm). Pad slides on the soft meat: a 10 mm pad
    # stroke moved the support half ~2-3 mm and left the kerf of a through-cut closed in >= 1 segment (v3 formal:
    # 114 of 346 probes on separated meat said NOT separated). Chosen on tuning seeds 47000-47199 (lab, same
    # post-cut states: FN 10/33 -> 4/33, FP 0 -> 0 on 18 partial cuts, min follow ratio of partial cuts 0.030 -> 0.039);
    # thresholds (verify_follow_ratio, fl_verify_min_kerf) unchanged. 0 = use verify_probe_distance (v3).
    fl_probe_drag: float = 0.020    # >0: drag distance (m) for the fillet probe instead of verify_probe_distance
    fl_probe_regrip: float = 0.0    # >0: before probing, lift the pad and re-press it this far (m, pad centre) from the executed line
    fl_probe_frames: int = 0        # >0: also measure the kerf on this many camera frames while the drag is held; per-segment max
    fl_probe_unload: float = 0.0    # >0: after the drag, lower the pad force target to this (N) before the kerf frames
    fl_probe_hold: float = 0.3      # settle time (s) after the drag before the 'after' view
    fillet_skin: int = 0            # 1 = fixed-topology preview skin instead of the cut-aware meatrender mesh
    knife_model: str = 'knife6'
    # v3 scene randomisation (defaults = v2 scene, physics unchanged).
    # fl_mesh: tet-mesh asset in assets/fillet/<name>.npz (shape variant);
    # fl_scale_*: anisotropic scale of the fillet in its local frame
    # (x width, y length, z thickness) applied to nodes and render surface.
    fl_mesh: str = 'fillet_v1'
    fl_scale_x: float = 1.0
    fl_scale_y: float = 1.0
    fl_scale_z: float = 1.0
    # v3: 1 = the knife-tissue model (blade faces + process zone) is active
    # for the whole episode, whatever the controller does (needed so an
    # end-to-end policy and the skill executor face the same physics; in v2
    # only the cut skill enabled it). 0 = v2 behaviour.
    knife_contact_always: int = 0

    def __post_init__(self):
        if self.dt is None:self.dt=0.0005 if self.tissue_model=='fillet' else 0.001

    def validate(self):
        CHOICES={'tissue_model':('box','fillet'),'knife_model':('box','knife6'),'fl_mesh':FILLET_MESHES}
        for key,allowed in CHOICES.items():
            if getattr(self,key) not in allowed:raise ValueError(f'{key} must be one of {allowed}')
        for key,value in self.dump().items():
            if key in CHOICES:continue
            if not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value):
                raise ValueError(f'{key} must be finite and numeric')
        for key in ('control_hz','camera_hz','nx','ny_half','nz','image_width','image_height','max_agent_steps','recover_observe_attempts'):
            if not isinstance(getattr(self,key),int) or getattr(self,key)<=0:raise ValueError(f'{key} must be a positive integer')
        for key in ('length','width','height','node_radius','spring_c','process_stiffness','seam_k','cut_band','seam_tolerance','filter_tau','feed_limit','cut_timeout','max_episode_time','verify_probe_force','verify_probe_distance','verify_follow_ratio','fl_density','fl_node_radius','fl_k','fl_k_ratio','fl_c','fl_bulk','fl_gc','fl_gc_ratio','fl_band','fl_contact_k','fl_contact_margin','fl_sep_mass_fraction','fl_scale_x','fl_scale_y','fl_scale_z'):
            if getattr(self,key)<=0:raise ValueError(f'{key} must be positive')
        if min(self.force_noise,self.position_jitter,self.max_recoveries,self.yaw_jitter)<0:raise ValueError('noise, jitter and recoveries cannot be negative')
        if self.align_yaw not in (0,1):raise ValueError('align_yaw must be 0 or 1')
        if not 0 < self.dt <= 0.002:
            raise ValueError("dt must be in (0, 0.002]")
        if min(self.nx, self.ny_half, self.nz) < 2:
            raise ValueError("grid dimensions must be >= 2")
        if min(self.mass, self.spring_k, self.fracture_gc, self.process_length) <= 0:
            raise ValueError("material parameters must be positive")
        if not 0 < self.target_force < self.max_force:
            raise ValueError("target_force must be below max_force")
        if not 0 < self.hold_force < self.max_hold_force:
            raise ValueError("hold_force must be below max_hold_force")
        if self.control_hz*self.dt > 1:
            raise ValueError("control rate exceeds physics rate")
        return self

    def dump(self):
        return asdict(self)

    def digest(self):
        return hashlib.sha256(json.dumps(self.dump(),sort_keys=True).encode()).hexdigest()

    @classmethod
    def load(cls, path=None, **overrides):
        data = json.loads(Path(path).read_text()) if path else {}
        data.update({k:v for k,v in overrides.items() if v is not None})
        unknown=set(data)-{f.name for f in fields(cls)}
        if unknown: raise ValueError(f"Unknown config keys: {sorted(unknown)}")
        return cls(**data).validate()
