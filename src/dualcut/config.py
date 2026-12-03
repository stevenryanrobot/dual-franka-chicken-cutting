from dataclasses import dataclass, asdict, fields
from pathlib import Path
import hashlib
import json
import math

ROOT = Path(__file__).resolve().parents[2]

@dataclass
class Config:
    dt: float = 0.001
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
    tissue_model: str = 'box'
    knife_model: str = 'box'

    def validate(self):
        CHOICES={'tissue_model':('box','fillet'),'knife_model':('box','knife6')}
        for key,allowed in CHOICES.items():
            if getattr(self,key) not in allowed:raise ValueError(f'{key} must be one of {allowed}')
        for key,value in self.dump().items():
            if key in CHOICES:continue
            if not isinstance(value,(int,float)) or isinstance(value,bool) or not math.isfinite(value):
                raise ValueError(f'{key} must be finite and numeric')
        for key in ('control_hz','camera_hz','nx','ny_half','nz','image_width','image_height','max_agent_steps','recover_observe_attempts'):
            if not isinstance(getattr(self,key),int) or getattr(self,key)<=0:raise ValueError(f'{key} must be a positive integer')
        for key in ('length','width','height','node_radius','spring_c','process_stiffness','seam_k','cut_band','seam_tolerance','filter_tau','feed_limit','cut_timeout','max_episode_time','verify_probe_force','verify_probe_distance','verify_follow_ratio'):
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
