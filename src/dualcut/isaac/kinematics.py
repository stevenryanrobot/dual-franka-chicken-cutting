"""Backend-neutral Panda kinematics parsed from the same MJCF used to build the
Isaac articulation (Menagerie panda.xml + rigidly mounted tool).

Used for IK on *private* state (never written to the executed robot) and to
cross-check Isaac link poses in stage 1.
"""
import xml.etree.ElementTree as ET
import numpy as np

from ..control import orientation_error


def quat_wxyz_to_mat(q):
    w, x, y, z = np.asarray(q, float) / np.linalg.norm(q)
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                     [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                     [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)]])


def mat_to_quat_wxyz(R):
    R = np.asarray(R, float)
    t = np.trace(R)
    if t > 0:
        s = np.sqrt(t + 1.0) * 2
        q = [0.25 * s, (R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s]
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2]) * 2
        q = [(R[2, 1] - R[1, 2]) / s, 0.25 * s, (R[0, 1] + R[1, 0]) / s, (R[0, 2] + R[2, 0]) / s]
    elif R[1, 1] > R[2, 2]:
        s = np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2]) * 2
        q = [(R[0, 2] - R[2, 0]) / s, (R[0, 1] + R[1, 0]) / s, 0.25 * s, (R[1, 2] + R[2, 1]) / s]
    else:
        s = np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1]) * 2
        q = [(R[1, 0] - R[0, 1]) / s, (R[0, 2] + R[2, 0]) / s, (R[1, 2] + R[2, 1]) / s, 0.25 * s]
    q = np.array(q)
    return q / np.linalg.norm(q) * (1 if q[0] >= 0 else -1)


def _vec(s, default):
    return np.array([float(v) for v in s.split()]) if s else np.array(default, float)


def parse_chain(mjcf_text):
    """Return the serial body chain link0..tool as a list of dicts."""
    root = ET.fromstring(mjcf_text)
    cls_default = root.find("default/default[@class='panda']/joint")
    default_range = _vec(cls_default.get('range'), [-2.8973, 2.8973])
    chain = []
    body = root.find('worldbody/body')
    while body is not None:
        joint = body.find('joint')
        info = dict(name=body.get('name'), pos=_vec(body.get('pos'), [0, 0, 0]),
                    R=quat_wxyz_to_mat(_vec(body.get('quat'), [1, 0, 0, 0])), joint=None)
        if joint is not None:
            info['joint'] = joint.get('name')
            info['axis'] = _vec(joint.get('axis'), [0, 0, 1])
            info['range'] = _vec(joint.get('range'), default_range)
        chain.append(info)
        kids = [c for c in body if c.tag == 'body']
        body = kids[0] if kids else None
    return chain


class PandaKinematics:
    def __init__(self, mjcf_text, base_pos=(0, 0, 0)):
        self.chain = parse_chain(mjcf_text)
        self.base = np.asarray(base_pos, float)
        self.joints = [b for b in self.chain if b['joint']]
        assert len(self.joints) == 7, 'expected 7 revolute joints'
        rng = np.array([b['range'] for b in self.joints])
        self.low, self.high = rng[:, 0] + .015, rng[:, 1] - .015
        self.range = rng

    def link_poses(self, q):
        """World pose of every body frame (dict name -> (p, R))."""
        p = self.base.copy(); R = np.eye(3); out = {}; k = 0
        for b in self.chain:
            p = p + R @ b['pos']; R = R @ b['R']
            if b['joint']:
                th = q[k]; k += 1
                ax = b['axis']; K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
                R = R @ (np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K)
            out[b['name']] = (p.copy(), R.copy())
        return out

    def fk(self, q, link='tool'):
        return self.link_poses(q)[link]

    def jacobian(self, q, link='tool'):
        p = self.base.copy(); R = np.eye(3); axes = []; origins = []; k = 0
        for b in self.chain:
            p = p + R @ b['pos']; R = R @ b['R']
            if b['joint']:
                axes.append(R @ b['axis']); origins.append(p.copy())
                th = q[k]; k += 1
                ax = b['axis']; K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
                R = R @ (np.eye(3) + np.sin(th) * K + (1 - np.cos(th)) * K @ K)
            if b['name'] == link:
                break
        tip = p
        Jp = np.stack([np.cross(a, tip - o) for a, o in zip(axes, origins)], axis=1)
        Jr = np.stack(axes, axis=1)
        return Jp, Jr

    def solve(self, pos, R_des, q0, max_iter=120, tolerance=.001):
        """Damped least squares identical in form to dualcut.control.Arm.solve."""
        q = np.array(q0, float).copy()
        for _ in range(max_iter):
            p, R = self.fk(q)
            epos = np.asarray(pos) - p
            erot = orientation_error(R_des, R)
            if np.linalg.norm(epos) < tolerance and np.linalg.norm(erot) < .025:
                return q, True
            Jp, Jr = self.jacobian(q)
            J = np.vstack([Jp, .25 * Jr]); e = np.r_[epos, .25 * erot]
            dq = J.T @ np.linalg.solve(J @ J.T + .002 ** 2 * np.eye(6), e)
            q = np.clip(q + np.clip(dq, -.12, .12), self.low, self.high)
        return q, False
