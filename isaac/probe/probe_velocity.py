"""Probe: PhysX-reported velocity vs position-difference velocity in static
loaded states (articulation tool under 1 N load; tissue nodes resting)."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from _common import start_app, write_result, log
app = start_app()
import numpy as np
from dualcut.config import Config
from dualcut.isaac.backend import IsaacCuttingSim
out = {}
for solver in ('TGS', 'PGS'):
    cfg = Config()
    sim = IsaacCuttingSim(cfg, arms=('right',), with_tissue=True, cameras=(), init_poses=True)
    if solver == 'PGS':
        sim.world.get_physics_context().set_solver_type('PGS')
    arm = sim.right
    sim.extra_wrench = ('right', np.array([0, 0, 1.0]), np.zeros(3), arm.pose()[0])
    rep = []; fd = []; qd = []; nrep = []; nfd = []
    for k in range(2000):
        p0 = arm.pose()[0]; n0 = sim._np.copy(); sim.extra_wrench = ('right', np.array([0, 0, 1.0]), np.zeros(3), p0)
        # apply tissue elastic forces like the backend (cut disabled)
        sim.step()
        if k > 1000:
            rep.append(arm.tcp_velocity()[0]); fd.append((arm.pose()[0] - p0) / cfg.dt); qd.append(sim._qd[0].copy())
            nrep.append(sim._nv.copy()); nfd.append((sim._np - n0) / cfg.dt)
    rep, fd, nrep, nfd = map(np.array, (rep, fd, nrep, nfd))
    out[solver] = {'tool_reported_v_mean': rep.mean(0), 'tool_fd_v_mean': fd.mean(0), 'tool_reported_minus_fd_rms': np.sqrt(((rep - fd) ** 2).mean(0)),
                   'dof_vel_mean': np.array(qd).mean(0), 'node_reported_v_absmax': float(np.abs(nrep).max()), 'node_fd_v_absmax': float(np.abs(nfd).max()),
                   'node_reported_vz_mean_bottom_layer': float(nrep[:, sim.tissue.rest[:, 2] < sim.tissue.rest[:, 2].min() + 1e-6, 2].mean()),
                   'node_fd_vz_mean_bottom_layer': float(nfd[:, sim.tissue.rest[:, 2] < sim.tissue.rest[:, 2].min() + 1e-6, 2].mean())}
    log(solver, out[solver])
    break  # world recreation in one process not supported; PGS run separately
write_result('probe_velocity', {'status': 'INFO', **out})
app.close()
