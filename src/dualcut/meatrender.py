"""Cut-aware dynamic rendering of the chicken fillet in MuJoCo.

What it does
------------
* The hi-res fillet surface ("skin") is driven by the PHYSICS nodes: every skin
  vertex is the barycentric interpolation of the 4 nodes of the tet it is
  embedded in (``embed_tet`` / ``embed_w``). No post-hoc model swap.
* Cutting (virtual-node style, cf. Molino et al. 2004 VNA): a tet whose
  unbroken edges no longer connect its 4 nodes is split into one *copy* per
  connected node group. In a copy, the real nodes of the group keep their
  simulated positions and the missing ("virtual") nodes are extrapolated with
  the local affine deformation of that side, fitted to the group's nodes and
  their neighbours reached through UNBROKEN links only. Skin vertices inside a
  split tet are assigned to a side in the REST configuration using the local
  cut plane through the broken-edge crossing points (``cross_t``), and skin
  triangles that straddle the cut are split along the cut line, each part
  driven by its own side. No triangle is ever stretched across a cut.
* Cut faces: each side of a split tet gets a cut polygon through the
  crossing points of the broken edges (moves with that side). Polygons on the
  boundary of the tet mesh are extended slightly and clipped to the rest skin
  volume so the cut face meets the skin. Cut faces use an "interior meat"
  material (deeper pink, wet, fascicle pattern aligned with the fibres).
* MuJoCo integration: two pre-allocated mesh assets (skin + cut). Each frame
  the vertex/normal (and on topology change the face/uv) arrays are rewritten
  in ``model.mesh_*`` and re-uploaded with ``mjr_uploadMesh``. Unused faces are
  degenerate. Because these are ordinary mesh geoms, RGB, depth and
  segmentation renders are all correct, with any ``mujoco.Renderer``.

Everything about the appearance is synthetic (procedural textures, made here).
"""
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
import scipy.sparse as sp
from scipy.spatial import cKDTree
import mujoco as mj

ROOT = Path(__file__).resolve().parents[2]
TEX_DIR = ROOT / 'assets' / 'textures'
SKIN_TEX = TEX_DIR / 'chicken_surface.png'
CUT_TEX = TEX_DIR / 'chicken_cut.png'
SKIN, CUT = 'meat_skin', 'meat_cut'          # mesh + geom names
PAIRS = ((0, 1), (0, 2), (0, 3), (1, 2), (1, 3), (2, 3))
FACES = ((1, 2, 3), (0, 2, 3), (0, 1, 3), (0, 1, 2))   # face opposite node k
EXTRA_SKIN_V, EXTRA_SKIN_F = 4000, 6000      # capacity beyond the intact skin
CUT_V, CUT_F = 12000, 16000                   # capacity of the cut-face mesh
SKIN_MAT = dict(specular='.4', shininess='.5', reflectance='0', emission='.06', rgba='1 1 1 1')
CUT_MAT = dict(specular='.6', shininess='.7', reflectance='0', emission='.32', rgba='1 1 1 1')


def fmt(a, p=9):
    return ' '.join(f'{float(v):.{p}g}' for v in np.asarray(a).ravel())


# --------------------------------------------------------------------------
# procedural textures (generated here -> no licence issue)
# --------------------------------------------------------------------------
def _periodic_noise(shape, sig, seed):
    """Smooth periodic Gaussian noise, std 1. sig = correlation length in
    texels per axis (row, col)."""
    rng = np.random.default_rng(seed)
    w = rng.normal(size=shape)
    fy = np.fft.fftfreq(shape[0])[:, None]; fx = np.fft.fftfreq(shape[1])[None, :]
    g = np.exp(-2 * np.pi ** 2 * ((fy * sig[0]) ** 2 + (fx * sig[1]) ** 2))
    n = np.real(np.fft.ifft2(np.fft.fft2(w) * g))
    return (n - n.mean()) / (n.std() + 1e-12)


def _sample_wrap(img, r, c):
    """Bilinear sample with wrap-around; r,c in texel units."""
    H, W = img.shape
    r0 = np.floor(r).astype(int); c0 = np.floor(c).astype(int); fr = r - r0; fc = c - c0
    g = lambda a, b: img[a % H, b % W]
    return ((1 - fr) * (1 - fc) * g(r0, c0) + (1 - fr) * fc * g(r0, c0 + 1)
            + fr * (1 - fc) * g(r0 + 1, c0) + fr * fc * g(r0 + 1, c0 + 1))


def _smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def make_surface_texture(path=SKIN_TEX, size=1024, fan=0.25, seed=11, flip_v=False):
    """Raw chicken-breast outer surface, in the fillet uv convention
    uv = (x/width+.5, y/length+.5) (local frame, fibres ~ +y, thick end -y).
    Pale pink, fibre striations fanning slightly across the width, darker and
    pinker toward the thick end, whitish fascia toward the rim."""
    from PIL import Image
    from . import fillet
    P = fillet.DEFAULT; L, Wd = P['length'], P['width']
    n = size
    v, u = (np.mgrid[0:n, 0:n] + .5) / n
    if flip_v: v = 1 - v                      # MuJoCo: PNG row 0 is v=0 (checked)
    x = (u - .5) * Wd; y = (v - .5) * L
    # fibre coordinate: lines dx/dy = fan*x/(W/2) -> x*exp(-fan*y/(W/2)) const
    psi = x * np.exp(-fan * y / (Wd / 2))
    fib = _periodic_noise((256, 1024), (24, 1.6), seed)          # long along rows
    mm = 1e3
    stri = _sample_wrap(fib, y * mm * 9, psi * mm * 14)          # ~0.7 mm streak pitch
    stri2 = _sample_wrap(fib, y * mm * 3.1 + 77, psi * mm * 4.3 + 31)
    mott = _sample_wrap(_periodic_noise((256, 256), (18, 18), seed + 1), y * mm * 2.2, x * mm * 2.2)
    fat = _sample_wrap(_periodic_noise((256, 256), (30, 4), seed + 2), y * mm * 1.6, psi * mm * 2.5)
    phi = np.arctan2(y, x); r = np.hypot(x, y) / fillet._outline(phi, L, Wd)
    thick = np.clip(.5 - y / L, 0, 1)                            # 1 at thick end
    base = np.array([.955, .745, .705])
    deep = np.array([.925, .640, .610])
    fascia = np.array([.975, .885, .850])
    col = base + (deep - base) * (thick ** 1.3)[..., None]
    col = col * (1 + .032 * stri[..., None] + .022 * stri2[..., None] + .045 * mott[..., None])
    col[..., 1:] *= (1 - .012 * stri[..., None])                  # dark streaks a bit redder
    a_f = np.clip(.22 * _smooth(fat, 1.2, 2.4), 0, .22) + .55 * _smooth(r, .78, 1.0)
    col = col * (1 - a_f[..., None]) + fascia * a_f[..., None]
    img = (np.clip(col, 0, 1) * 255 + .5).astype(np.uint8)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(path, optimize=True)
    return path


def make_cut_texture(path=CUT_TEX, size=512, tile_mm=30., seed=5):
    """Periodic interior-meat texture: muscle fascicles (Voronoi cells, ~1.5 mm)
    with lighter perimysium boundaries and fine noise, deeper/wetter pink.
    u is mapped along the fibre projection (stretched by 1/|cos|) so the same
    texture gives fascicle ends on cross-grain cuts and streaks along-grain."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    ncell = int((tile_mm / 1.4) ** 2)
    pts = rng.uniform(0, 1, (ncell, 2))
    g = (np.mgrid[0:size, 0:size].reshape(2, -1).T + .5) / size
    d, i = cKDTree(pts, boxsize=1.0).query(g, k=2)
    edge = (d[:, 1] - d[:, 0]) * size                                  # texels to boundary*2
    cellv = rng.normal(size=ncell)[i[:, 0]].reshape(size, size)
    edge = edge.reshape(size, size)
    fine = _periodic_noise((size, size), (1.2, 1.2), seed + 1)
    med = _periodic_noise((size, size), (10, 10), seed + 2)
    base = np.array([.95, .63, .60])
    col = base * (1 + .045 * cellv[..., None] + .035 * fine[..., None] + .04 * med[..., None])
    a = .38 * (1 - _smooth(edge, .6, 2.6))
    col = col * (1 - a[..., None]) + np.array([.96, .80, .76]) * a[..., None]
    img = (np.clip(col, 0, 1) * 255 + .5).astype(np.uint8)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(img).save(path, optimize=True)
    return path


def ensure_textures(force=False):
    if force or not SKIN_TEX.exists(): make_surface_texture()
    if force or not CUT_TEX.exists(): make_cut_texture()
    return SKIN_TEX, CUT_TEX


# --------------------------------------------------------------------------
# MJCF hooks (called from scene.py)
# --------------------------------------------------------------------------
def _placeholder(V, F, nv, nf, shrink):
    """Valid initial mesh of exactly nv vertices / nf faces. Rendered content
    is replaced by MeatRenderer.update() before the first frame."""
    c = V.mean(0)
    reps = int(np.ceil(nv / len(V)))
    k = np.arange(nv)
    verts = c + (V[k % len(V)] - c) * np.where(k < len(V), shrink, .3)[:, None]
    verts = verts + 1e-7 * np.c_[np.sin(k), np.cos(k), np.sin(.37 * k)] * (k >= len(V))[:, None]
    faces = np.concatenate([F + len(V) * r for r in range(reps + 1)])
    faces = faces[(faces < nv).all(1)]
    faces = np.resize(faces, (nf, 3))
    return verts, faces


def add_assets(asset, tissue, skin_extra=(EXTRA_SKIN_V, EXTRA_SKIN_F), cut_cap=(CUT_V, CUT_F)):
    """Add textures, materials and the two dynamic meshes to <asset>."""
    ensure_textures()
    ET.SubElement(asset, 'texture', name='chicken_surface', type='2d', file=str(SKIN_TEX))
    ET.SubElement(asset, 'texture', name='chicken_cut', type='2d', file=str(CUT_TEX))
    ET.SubElement(asset, 'material', name='meat_skin_mat', texture='chicken_surface', **SKIN_MAT)
    ET.SubElement(asset, 'material', name='meat_cut_mat', texture='chicken_cut', **CUT_MAT)
    V = np.asarray(tissue.surf_v_rest, float); F = np.asarray(tissue.surf_f, int)
    uv = np.asarray(tissue.surf_uv, float)
    for name, nv, nf, shrink in ((SKIN, len(V) + skin_extra[0], len(F) + skin_extra[1], 1.0),
                                 (CUT, cut_cap[0], cut_cap[1], .3)):
        v, f = _placeholder(V, F, nv, nf, shrink)
        n = v - v.mean(0); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        ET.SubElement(asset, 'mesh', name=name, vertex=fmt(v, 7), normal=fmt(n, 4),
                      texcoord=fmt(uv[np.arange(nv) % len(uv)], 5),
                      face=' '.join(map(str, f.ravel())), inertia='shell', maxhullvert='4')


def add_geoms(world, tissue=None, group='1'):
    """Add the two visual mesh geoms to <worldbody> (no collision, no mass)."""
    for name, mat in ((SKIN, 'meat_skin_mat'), (CUT, 'meat_cut_mat')):
        ET.SubElement(world, 'geom', name=name, type='mesh', mesh=name, material=mat,
                      contype='0', conaffinity='0', group=group, mass='0')


def add_to_mjcf(asset, world, tissue, **kw):
    add_assets(asset, tissue, **kw); add_geoms(world, tissue)


# --------------------------------------------------------------------------
# geometry helpers
# --------------------------------------------------------------------------
def _closest_on_tri(p, a, b, c):
    """Vectorised closest point on triangles (Ericson). Returns point and
    barycentric weights."""
    ab = b - a; ac = c - a; ap = p - a
    d1 = (ab * ap).sum(-1); d2 = (ac * ap).sum(-1)
    bp = p - b; d3 = (ab * bp).sum(-1); d4 = (ac * bp).sum(-1)
    cp = p - c; d5 = (ab * cp).sum(-1); d6 = (ac * cp).sum(-1)
    va = d3 * d6 - d5 * d4; vb = d5 * d2 - d1 * d6; vc = d1 * d4 - d3 * d2
    den = va + vb + vc; den = np.where(np.abs(den) < 1e-30, 1e-30, den)
    v = vb / den; w = vc / den; u = 1 - v - w
    W = np.stack([u, v, w], -1)
    def setw(m, val):
        W[m] = val
    # vertex regions
    m = (d1 <= 0) & (d2 <= 0); setw(m, [1, 0, 0])
    m2 = (d3 >= 0) & (d4 <= d3) & ~m; setw(m2, [0, 1, 0]); m |= m2
    m2 = (d6 >= 0) & (d5 <= d6) & ~m; setw(m2, [0, 0, 1]); m |= m2
    # edge regions
    m2 = (vc <= 0) & (d1 >= 0) & (d3 <= 0) & ~m
    t = d1 / np.where(m2, d1 - d3, 1); W[m2] = np.stack([1 - t[m2], t[m2], 0 * t[m2]], -1); m |= m2
    m2 = (vb <= 0) & (d2 >= 0) & (d6 <= 0) & ~m
    t = d2 / np.where(m2, d2 - d6, 1); W[m2] = np.stack([1 - t[m2], 0 * t[m2], t[m2]], -1); m |= m2
    m2 = (va <= 0) & ((d4 - d3) >= 0) & ((d5 - d6) >= 0) & ~m
    t = (d4 - d3) / np.where(m2, (d4 - d3) + (d5 - d6), 1)
    W[m2] = np.stack([0 * t[m2], 1 - t[m2], t[m2]], -1)
    q = W[..., :1] * a + W[..., 1:2] * b + W[..., 2:] * c
    return q, W


class SkinSDF:
    """Approximate signed distance to the rest skin (negative inside), from the
    closest point among the K nearest triangles, sign by interpolated vertex
    normal."""
    def __init__(self, V, F, k=10):
        self.V = V; self.F = F; self.k = k
        fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
        vn = np.zeros_like(V)
        for j in range(3): np.add.at(vn, F[:, j], fn)
        self.vn = vn / (np.linalg.norm(vn, axis=1, keepdims=True) + 1e-30)
        self.tree = cKDTree(V[F].mean(1))

    def __call__(self, P):
        P = np.atleast_2d(P)
        _, idx = self.tree.query(P, k=self.k)
        f = self.F[idx]                                   # (n,k,3)
        a, b, c = (self.V[f[..., j]] for j in range(3))
        q, W = _closest_on_tri(P[:, None, :], a, b, c)
        d = np.linalg.norm(P[:, None, :] - q, axis=-1)
        j = np.argmin(d, 1); r = np.arange(len(P))
        n = (W[r, j, :, None] * self.vn[f[r, j]]).sum(1)
        s = np.sign(((P - q[r, j]) * n).sum(-1)); s[s == 0] = 1
        return s * d[r, j]


def _bary_inv(X, T):
    a = X[T[:, 0]]
    M = np.stack([X[T[:, 1]] - a, X[T[:, 2]] - a, X[T[:, 3]] - a], -1)
    return np.linalg.inv(M)


def _quat_mat(q):
    R = np.zeros(9); mj.mju_quat2Mat(R, np.asarray(q, float)); return R.reshape(3, 3)


# --------------------------------------------------------------------------
# main renderer
# --------------------------------------------------------------------------
class MeatRenderer:
    """Cut-aware fillet renderer. ``tissue`` must expose rest, R0, tets, edges,
    broken, cross_t, (fiber_local), surf_v_rest, surf_f, surf_uv, embed_tet,
    embed_w. Call ``update(renderer_or_context, p)`` before each render."""

    def __init__(self, model, tissue, ext=0.004, cut_tile=0.03):
        self.model = model; self.t = tissue; self.ext = ext; self.cut_tile = cut_tile
        self.side_radius = 0.006
        X = self.X = np.asarray(tissue.rest, float); N = self.N = len(X)
        self.T = np.asarray(tissue.tets, int); E = self.E = np.asarray(tissue.edges, int)
        self.R0 = np.asarray(getattr(tissue, 'R0', np.eye(3)), float)
        self.Sv = np.asarray(tissue.surf_v_rest, float); self.Sf = np.asarray(tissue.surf_f, int)
        self.Suv = np.asarray(tissue.surf_uv, float)
        self.etet = np.asarray(tissue.embed_tet, int); self.ew = np.asarray(tissue.embed_w, float)
        lut = -np.ones(N * N, int)
        lut[np.minimum(E[:, 0], E[:, 1]) * N + np.maximum(E[:, 0], E[:, 1])] = np.arange(len(E))
        self.tet_edges = np.stack([lut[np.minimum(self.T[:, i], self.T[:, j]) * N
                                       + np.maximum(self.T[:, i], self.T[:, j])] for i, j in PAIRS], 1)
        if (self.tet_edges < 0).any(): raise ValueError('tissue.edges must contain every tet edge')
        fk = np.concatenate([np.sort(self.T[:, list(f)], 1) for f in FACES])
        kk = (fk[:, 0] * N + fk[:, 1]) * N + fk[:, 2]
        u, cnt = np.unique(kk, return_counts=True); self.bface = set(u[cnt == 1].tolist())
        M = len(self.T); self.face_nb = -np.ones((M, 4), int)       # tet across face k
        o = np.argsort(kk, kind='stable'); ks = kk[o]; same = np.nonzero(ks[1:] == ks[:-1])[0]
        for i in same:
            a, b = o[i], o[i + 1]
            self.face_nb[a % M, a // M] = b % M; self.face_nb[b % M, b // M] = a % M
        self.Binv = _bary_inv(X, self.T)
        self.sdf = SkinSDF(self.Sv, self.Sf)
        # skin base rows (intact embedding)
        S = len(self.Sv)
        self.W0 = sp.csr_matrix((self.ew.ravel(), self.T[self.etet].ravel(),
                                 np.arange(0, 4 * S + 1, 4)), shape=(S, N))
        # MuJoCo mesh bookkeeping
        m = model
        self.mesh = {}
        for name in (SKIN, CUT):
            mid = m.mesh(name).id; gid = m.geom(name).id
            if m.geom_bodyid[gid] != 0: raise ValueError(f'{name} geom must be on the world body')
            self.mesh[name] = dict(id=mid, vadr=int(m.mesh_vertadr[mid]), vnum=int(m.mesh_vertnum[mid]),
                                   nadr=int(m.mesh_normaladr[mid]), nnum=int(m.mesh_normalnum[mid]),
                                   tadr=int(m.mesh_texcoordadr[mid]), tnum=int(m.mesh_texcoordnum[mid]),
                                   fadr=int(m.mesh_faceadr[mid]), fnum=int(m.mesh_facenum[mid]),
                                   pos=m.geom_pos[gid].copy(), R=_quat_mat(m.geom_quat[gid]))
            g = self.mesh[name]
            if not (g['vnum'] == g['nnum'] == g['tnum']):
                raise ValueError(f'{name}: vertex/normal/texcoord counts differ')
        self._key = None; self.version = 0; self._uploaded = {}; self._p_key = None; self._frame_no = 0
        self._cut_frame = None
        self.stats = {}
        self.rebuild(np.zeros(len(E), bool), np.full(len(E), np.nan))

    # ------------------------------------------------------------------ topology
    def _split_tets(self, broken):
        split = {}
        for t in np.nonzero(broken[self.tet_edges].any(1))[0]:
            par = [0, 1, 2, 3]
            def f(i):
                while par[i] != i: i = par[i]
                return i
            for k, (i, j) in enumerate(PAIRS):
                if not broken[self.tet_edges[t, k]]:
                    a, b = f(i), f(j)
                    if a != b: par[max(a, b)] = min(a, b)
            r = [f(i) for i in range(4)]; u = sorted(set(r))
            if len(u) > 1: split[int(t)] = [u.index(x) for x in r]
        return split

    def _frame(self, a):
        """Local affine frame of node a from unbroken neighbourhood: returns
        (anchor ids, G) with x(P) = x_a + sum_j x_j * (G_j . (P - X_a))."""
        if a in self._frames: return self._frames[a]
        X = self.X; ring = {a}; front = {a}
        for _ in range(5):
            new = set()
            for i in front: new.update(self._adj[i])
            new -= ring; ring |= new; front = new
            idx = np.array(sorted(ring)); D = X[idx] - X[idx].mean(0); M = D.T @ D
            ev = np.linalg.eigvalsh(M)
            if len(idx) >= 5 and ev[0] > .04 * ev[-1]: break
            if not new: break
        M = M + (1e-9 + 1e-4 * np.trace(M)) * np.eye(3)
        out = (idx, D @ np.linalg.inv(M)); self._frames[a] = out
        return out

    def _frame_eval(self, a, P):
        """Weight row(s) (dense, N) of points P (k,3) extrapolated from node a."""
        idx, G = self._frame(a); P = np.atleast_2d(P)
        w = np.zeros((len(P), self.N)); w[:, a] = 1
        w[:, idx] += (P - self.X[a]) @ G.T
        return w

    def _cross_point(self, e, a, broken_t):
        """Rest crossing point of broken edge e, and parameter from node a."""
        i, j = self.E[e]; t = broken_t[e]
        if not np.isfinite(t): t = .5
        t = float(np.clip(t, .02, .98))
        ta = t if i == a else 1 - t
        b = j if i == a else i
        return self.X[a] + ta * (self.X[b] - self.X[a])

    def rebuild(self, broken, cross_t):
        broken = np.asarray(broken, bool); cross_t = np.asarray(cross_t, float)
        self._broken = broken
        X = self.X; N = self.N; T = self.T
        A = np.zeros((N, N), bool); ub = self.E[~broken]
        A[ub[:, 0], ub[:, 1]] = A[ub[:, 1], ub[:, 0]] = True
        self._A = A; self._adj = [np.nonzero(A[i])[0].tolist() for i in range(N)]
        self._frames = {}
        split = self._split_tets(broken)
        # ---- copies: (tet, comp) -> corners (4,N) dense, real nodes, plane
        copies = {}
        for t, lab in split.items():
            nodes = T[t]
            for c in range(max(lab) + 1):
                real = [int(nodes[k]) for k in range(4) if lab[k] == c]
                C = np.zeros((4, N))
                for k in range(4):
                    if lab[k] == c: C[k, nodes[k]] = 1
                    else: C[k] = np.mean([self._frame_eval(a, X[nodes[k]])[0] for a in real], 0)
                pts = []; keys = []
                for k in range(4):
                    if lab[k] != c: continue
                    for l in range(4):
                        if lab[l] == c: continue
                        e = self.tet_edges[t, PAIRS.index((min(k, l), max(k, l)))]
                        pts.append(self._cross_point(e, int(nodes[k]), cross_t)); keys.append((int(e), int(nodes[k])))
                pts = np.array(pts); o = pts.mean(0)
                # normal: plane fit of the crossing points if well conditioned,
                # else mean direction of the cut edges (from this side outward)
                ed = np.array([X[b] - X[a] if a == self.E[e][0] else X[self.E[e][0]] - X[a]
                               for (e, a), b in zip(keys, [self.E[e][1] for e, _ in keys])])
                ed /= np.linalg.norm(ed, axis=1, keepdims=True); n_e = ed.sum(0)
                sv, vt = np.linalg.svd(pts - o)[1:]
                n_e = n_e / (np.linalg.norm(n_e) + 1e-30)
                good = len(pts) >= 3 and sv[1] > .3 * sv[0] and abs(vt[-1] @ n_e) > .5
                n = vt[-1] if good else n_e
                if n @ n_e < 0: n = -n
                n = n / (np.linalg.norm(n) + 1e-30)
                copies[(t, c)] = dict(C=C, real=set(real), o=o, n=n, pts=pts, keys=keys, lab=lab, good=good)
        self.copies = copies; self.split = split
        self._build_cut(split, copies, cross_t)      # also builds the rest cut soup
        self._build_skin(split, copies)
        self.version += 1; self._p_key = None
        self.stats.update(split_tets=len(split), skin_v=self.skin_W.shape[0], skin_f=len(self.skin_f),
                          cut_v=self.cut_W.shape[0], cut_f=len(self.cut_f))

    # ------------------------------------------------------------------ skin
    def _copy_of_vertex(self, i):
        t = int(self.etet[i])
        if t not in self.split: return ('w', t)
        lab = self.split[t]; q = self.Sv[i]
        best = None
        for c in range(max(lab) + 1):
            cp = self.copies[(t, c)]; s = (q - cp['o']) @ cp['n']
            if best is None or s < best[0]: best = (s, c)
        return (t, best[1])

    def _real(self, cid):
        return set(self.T[cid[1]].tolist()) if cid[0] == 'w' else self.copies[cid]['real']

    def _compat(self, ca, cb):
        if ca == cb: return True
        key = (ca, cb)
        r = self._compat_cache.get(key)
        if r is None:
            sa, sb = self._real(ca), self._real(cb)
            r = bool(sa & sb) or bool(self._A[np.ix_(list(sa), list(sb))].any())
            self._compat_cache[key] = self._compat_cache[(cb, ca)] = r
        return r

    def _row_in_copy(self, cid, q):
        """Dense weight row of rest point q evaluated in copy cid."""
        t = cid[1] if cid[0] == 'w' else cid[0]
        l = self.Binv[t] @ (q - self.X[self.T[t, 0]]); w = np.r_[1 - l.sum(), l]
        if cid[0] == 'w':
            r = np.zeros(self.N); np.add.at(r, self.T[t], w); return r
        return w @ self.copies[cid]['C']

    def _plane_s(self, cu, qu, qw):
        """Fraction from qu to qw where the cut plane of copy cu is crossed."""
        if cu[0] == 'w': return None
        cp = self.copies[cu]; du = (qu - cp['o']) @ cp['n']; dw = (qw - cp['o']) @ cp['n']
        if du < 0 < dw: return du / (du - dw)
        return None

    def _soup_closest(self, Q, k=16):
        sp_ = self._soup; Q = np.atleast_2d(Q)
        k = min(k, len(sp_['P'])); _, idx = sp_['tree'].query(Q, k=k); idx = idx.reshape(len(Q), k)
        P = sp_['P'][idx]
        cp, _ = _closest_on_tri(Q[:, None, :], P[..., 0, :], P[..., 1, :], P[..., 2, :])
        d = np.linalg.norm(cp - Q[:, None, :], axis=-1); j = np.argmin(d, 1); r = np.arange(len(Q))
        tri = idx[r, j]
        return d[r, j], ((Q - cp[r, j]) * sp_['n'][tri]).sum(-1), tri

    def _seg_hit(self, qa, qb, k=16):
        """Parameter in [0,1] where segment qa->qb crosses the rest cut soup."""
        if self._soup is None: return None
        sp_ = self._soup; k = min(k, len(sp_['P']))
        _, idx = sp_['tree'].query(.5 * (qa + qb), k=k); idx = np.atleast_1d(idx)
        P = sp_['P'][idx]; d = qb - qa
        e1 = P[:, 1] - P[:, 0]; e2 = P[:, 2] - P[:, 0]; h = np.cross(d, e2); a = (e1 * h).sum(-1)
        ok = np.abs(a) > 1e-18; f = 1 / np.where(ok, a, 1); s = qa - P[:, 0]
        u = f * (s * h).sum(-1); qv = np.cross(s, e1); v = f * (qv @ d); tt = f * (e2 * qv).sum(-1)
        hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (tt >= 0) & (tt <= 1)
        if not hit.any(): return None
        tt = tt[hit]; return float(tt[np.argmin(np.abs(tt - .5))])

    def _other_comp(self, t, c, q):
        lab = self.split[t]; best = None
        for c2 in range(max(lab) + 1):
            if c2 == c: continue
            cp = self.copies[(t, c2)]; s = (q - cp['o']) @ cp['n']
            if best is None or s < best[0]: best = (s, c2)
        return (t, best[1])

    def _side_copy(self, i, d, sgn, tri):
        """Copy driving skin vertex i near the cut: side from the nearest
        rest cut-surface triangle; keep the own embedding when it is on that
        side (more accurate), else extrapolate from the side's copy."""
        own = self._copy_of_vertex(i)
        if d > self.side_radius or abs(sgn) < .3 * d: return own
        t, c = self._soup['side'][tri]
        side = (t, c) if sgn < 0 else self._other_comp(t, c, self.Sv[i])
        return own if self._compat(own, side) else side

    def _build_skin(self, split, copies):
        S = len(self.Sv); F = self.Sf
        self._compat_cache = {}
        cid = [('w', int(t)) for t in self.etet]
        rows = {}                                        # vertex idx -> dense row (split region)
        if split:
            sn = np.zeros(self.N, bool); sn[self.T[list(split.keys())].ravel()] = True
            near = np.nonzero(sn[self.T[self.etet]].any(1))[0]
            if self._soup is not None and len(near):
                d, sg, tri = self._soup_closest(self.Sv[near])
                for k, i in enumerate(near):
                    cid[i] = self._side_copy(int(i), d[k], sg[k], int(tri[k]))
            for i in near:
                if cid[i] != ('w', int(self.etet[i])): rows[int(i)] = self._row_in_copy(cid[i], self.Sv[i])
        # faces needing a check: vertices in different copies
        cf = np.array([hash(c) for c in cid]) if S else np.zeros(0)
        need = np.nonzero((cf[F[:, 0]] != cf[F[:, 1]]) | (cf[F[:, 1]] != cf[F[:, 2]]))[0]
        keep = np.ones(len(F), bool)
        extra_rows = []; extra_uv = []; extra_key = {}; new_faces = []
        dropped = 0

        def xpoint(u, w, side):
            """Skin split point on skin edge (u,w), driven by the copy of `side`."""
            key = (min(u, w), max(u, w), side)
            if key in extra_key: return extra_key[key]
            a, b = key[0], key[1]
            s = self._seg_hit(self.Sv[a], self.Sv[b])
            if s is None: s = self._plane_s(cid[a], self.Sv[a], self.Sv[b])
            if s is None:
                s2 = self._plane_s(cid[b], self.Sv[b], self.Sv[a]); s = None if s2 is None else 1 - s2
            if s is None: s = .5
            q = self.Sv[a] + s * (self.Sv[b] - self.Sv[a])
            extra_rows.append(self._row_in_copy(cid[side], q))
            extra_uv.append(self.Suv[a] + s * (self.Suv[b] - self.Suv[a]))
            idx = S + len(extra_rows) - 1; extra_key[key] = idx
            return idx

        for f in need:
            u, v, w = (int(x) for x in F[f])
            cu, cv, cw = cid[u], cid[v], cid[w]
            uv_, vw_, wu_ = self._compat(cu, cv), self._compat(cv, cw), self._compat(cw, cu)
            n = uv_ + vw_ + wu_
            # n==2 is non-transitive: only near a crack tip where both sides
            # are still materially connected -> keep the triangle intact.
            if n >= 2: continue
            keep[f] = False
            if n == 0: dropped += 1; continue
            lone = w if uv_ else (u if vw_ else v)   # the vertex on its own side
            L, P, Q = (u, v, w) if lone == u else ((v, w, u) if lone == v else (w, u, v))
            xp_L = xpoint(L, P, L); xq_L = xpoint(L, Q, L)
            xp_P = xpoint(L, P, P); xq_Q = xpoint(L, Q, Q)
            new_faces += [(L, xp_L, xq_L), (xp_P, P, Q), (xp_P, Q, xq_Q)]
        base = np.asarray(F[keep])
        faces = np.concatenate([base, np.array(new_faces, int).reshape(-1, 3)]) if new_faces else base
        nv = S + len(extra_rows)
        cap = self.mesh[SKIN]
        if nv > cap['vnum'] or len(faces) > cap['fnum']:
            raise RuntimeError(f'skin capacity exceeded ({nv} v / {len(faces)} f)')
        # assemble sparse W
        W = self.W0
        if rows or extra_rows:
            W = sp.lil_matrix(self.W0)
            for i, r in rows.items():
                nz = np.flatnonzero(np.abs(r) > 1e-14); W.rows[i] = nz.tolist(); W.data[i] = r[nz].tolist()
            W = W.tocsr()
            if extra_rows:
                R = np.array(extra_rows); R[np.abs(R) < 1e-14] = 0
                W = sp.vstack([W, sp.csr_matrix(R)]).tocsr()
        self.skin_W = W.tocsr(); self.skin_f = faces.astype(np.int32)
        self.skin_uv = np.r_[self.Suv, np.array(extra_uv).reshape(-1, 2)]
        self.skin_cid = cid; self.stats['skin_dropped'] = dropped
        self.skin_B = self._incidence(self.skin_W.shape[0], self.skin_f)

    @staticmethod
    def _incidence(nv, f):
        r = f.ravel(); c = np.repeat(np.arange(len(f)), 3)
        return sp.csr_matrix((np.ones(len(r)), (r, c)), shape=(nv, len(f)))

    # ------------------------------------------------------------------ cut faces
    def _build_cut(self, split, copies, cross_t):
        N = self.N
        vk = {}; vpos = []; vrow = []
        def vid(key, q, row):
            if key not in vk:
                vk[key] = len(vpos); vpos.append(q); vrow.append(row)
            return vk[key]
        tris = []; tri_side = []
        for (t, c), cp in copies.items():
            pts, keys, n = cp['pts'], cp['keys'], cp['n']
            # order polygon around its normal
            e1 = pts[0] - cp['o']; e1 -= n * (e1 @ n); e1 /= np.linalg.norm(e1) + 1e-30; e2 = np.cross(n, e1)
            ang = np.arctan2((pts - cp['o']) @ e2, (pts - cp['o']) @ e1); order = np.argsort(ang)
            pts = pts[order]; keys = [keys[k] for k in order]
            ids = [vid(('c',) + k, p, self._frame_eval(k[1], p)[0]) for k, p in zip(keys, pts)]
            poly = list(range(len(ids)))
            # boundary extensions
            lab = cp['lab']; nodes = self.T[t]
            ext = []
            for a in range(len(ids)):
                b = (a + 1) % len(ids)
                ea, eb = self.E[keys[a][0]], self.E[keys[b][0]]
                fn = sorted(set(ea.tolist()) | set(eb.tolist()))
                if len(fn) != 3 or ((fn[0] * N + fn[1]) * N + fn[2]) not in self.bface: continue
                d = pts[b] - pts[a]; m = np.cross(n, d); m /= np.linalg.norm(m) + 1e-30
                if m @ (pts[a] - pts.mean(0)) < 0: m = -m
                # extension points move with the frame of their crossing point's node
                qa_, qb_ = pts[a] + m * self.ext, pts[b] + m * self.ext
                ia = vid(('e', t, c, a, b, 0), qa_, self._frame_eval(keys[a][1], qa_)[0])
                ib = vid(('e', t, c, a, b, 1), qb_, self._frame_eval(keys[b][1], qb_)[0])
                ext.append((ids[a], ia, ib, ids[b]))
            # fan triangulation, then orient along n
            tl = [(ids[0], ids[i], ids[i + 1]) for i in range(1, len(ids) - 1)]
            for (pa, ia, ib, pb) in ext: tl += [(pa, ia, ib), (pa, ib, pb)]
            for tri in tl:
                P = np.array([vpos[i] for i in tri])
                if np.cross(P[1] - P[0], P[2] - P[0]) @ n < 0: tri = (tri[0], tri[2], tri[1])
                tris.append(tri); tri_side.append((t, c))
        # rest-space cut surface soup (copies only) for skin side / crossing queries
        if tris:
            P = np.array([[vpos[i] for i in tri] for tri in tris])
            nn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
            nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-30
            self._soup = dict(P=P, n=nn, side=list(tri_side), tree=cKDTree(P.mean(1)))
        else:
            self._soup = None
        # crack front: a whole tet that already has broken edges shows its
        # faces that border a split neighbour (bottom of a partial cut)
        cand = np.nonzero(self._broken[self.tet_edges].any(1))[0]
        for t in cand:
            if int(t) in split: continue
            for k, fl in enumerate(FACES):
                nb = self.face_nb[t, k]
                if nb < 0 or int(nb) not in split: continue
                lab = split[int(nb)]; comp = {int(self.T[nb, j]): lab[j] for j in range(4)}
                fn = [int(self.T[t, j]) for j in fl]
                if len({comp[v] for v in fn}) < 2: continue
                ids = []
                for v in fn:
                    r = np.zeros(N); r[v] = 1; ids.append(vid(('n', v), self.X[v], r))
                P = self.X[fn]; out_dir = P.mean(0) - self.X[self.T[t, k]]
                tri = tuple(ids)
                if np.cross(P[1] - P[0], P[2] - P[0]) @ out_dir < 0: tri = (tri[0], tri[2], tri[1])
                tris.append(tri); tri_side.append((int(t), -1))
        nv0 = len(vpos)
        if tris:
            Q = np.array(vpos)
            sd = self.sdf(Q); inside = sd <= 2e-4
            # clip against skin
            out = []
            xk = {}
            need = set()
            for tri in tris:
                fl = inside[list(tri)]
                if fl.all() or not fl.any(): continue
                for a in range(3):
                    i, j = tri[a], tri[(a + 1) % 3]
                    if inside[i] != inside[j]: need.add((min(i, j), max(i, j)))
            need = sorted(need)
            if need:
                I = np.array(need); qa = Q[I[:, 0]]; qb = Q[I[:, 1]]
                ina = inside[I[:, 0]]
                lo = np.where(ina[:, None], qa, qb); hi = np.where(ina[:, None], qb, qa)
                s_lo = np.zeros(len(I)); s_hi = np.ones(len(I))
                for _ in range(18):
                    sm = .5 * (s_lo + s_hi); pm = lo + sm[:, None] * (hi - lo)
                    ins = self.sdf(pm) <= 2e-4
                    s_lo = np.where(ins, sm, s_lo); s_hi = np.where(ins, s_hi, sm)
                for k, (i, j) in enumerate(need):
                    s = .5 * (s_lo[k] + s_hi[k])
                    a, b = (i, j) if ina[k] else (j, i)
                    q = Q[a] + s * (Q[b] - Q[a]); r = vrow[a] + s * (vrow[b] - vrow[a])
                    xk[(i, j)] = vid(('x', i, j), q, r)
            for tri, side in zip(tris, tri_side):
                fl = inside[list(tri)]
                if fl.all(): out.append(tri); continue
                if not fl.any(): continue
                poly = []
                for a in range(3):
                    i, j = tri[a], tri[(a + 1) % 3]
                    if inside[i]: poly.append(i)
                    if inside[i] != inside[j]: poly.append(xk[(min(i, j), max(i, j))])
                out += [(poly[0], poly[k], poly[k + 1]) for k in range(1, len(poly) - 1)]
            tris = out
        # compact (drop unused vertices)
        f = np.array(tris, int).reshape(-1, 3)
        used = np.unique(f) if len(f) else np.zeros(0, int)
        remap = -np.ones(len(vpos), int); remap[used] = np.arange(len(used))
        f = remap[f]
        Q = np.array(vpos).reshape(-1, 3)[used]; R = np.array(vrow).reshape(-1, N)[used]
        cap = self.mesh[CUT]
        if len(Q) > cap['vnum'] or len(f) > cap['fnum']:
            raise RuntimeError(f'cut capacity exceeded ({len(Q)} v / {len(f)} f)')
        R[np.abs(R) < 1e-14] = 0
        self.cut_W = sp.csr_matrix(R, shape=(len(Q), N)); self.cut_f = f.astype(np.int32)
        self.cut_rest = Q
        self.cut_uv = self._cut_uv(Q, f)
        self.cut_B = self._incidence(len(Q), self.cut_f)

    def _local(self, pts):
        """World -> tissue local frame (rest placement)."""
        t = self.t; off = getattr(t, 'offset', None)
        if off is None and hasattr(t, 'local_rest'):
            off = self.X[0] - np.asarray(t.local_rest, float)[0] @ self.R0.T
        if off is None: off = self.X.mean(0)
        return (pts - off) @ self.R0

    def _fiber_world(self, pts):
        """Fibre directions (world) at rest points; accepts tissue.fiber_local
        as a callable (local points), an (N,3) per-node or (E,3) per-edge array
        (local frame), or tissue.fiber_local_at(local points). Fallback +y."""
        t = self.t; fl = getattr(t, 'fiber_local', None); d = None
        try:
            if callable(fl): d = np.asarray(fl(self._local(pts)), float)
            elif hasattr(t, 'fiber_local_at'): d = np.asarray(t.fiber_local_at(self._local(pts)), float)
            elif fl is not None:
                fl = np.asarray(fl, float)
                if fl.shape == (self.N, 3): d = fl[cKDTree(self.X).query(pts)[1]]
                elif fl.shape == (len(self.E), 3):
                    mid = .5 * (self.X[self.E[:, 0]] + self.X[self.E[:, 1]])
                    d = fl[cKDTree(mid).query(pts)[1]]
        except Exception:
            d = None
        if d is None or d.shape != pts.shape: d = np.tile([0., 1., 0.], (len(pts), 1))
        d = d @ self.R0.T
        return d / (np.linalg.norm(d, axis=1, keepdims=True) + 1e-30)

    def _cut_uv(self, Q, f):
        if len(f) == 0: return np.zeros((len(Q), 2))
        P = Q[f]; fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        ref = fn[np.argmax(np.linalg.norm(fn, axis=1))]
        fn = fn * np.sign(fn @ ref + 1e-30)[:, None]
        n = fn.sum(0); n /= np.linalg.norm(n) + 1e-30
        if self._cut_frame is not None and abs(self._cut_frame[0] @ n) > np.cos(np.radians(25)):
            n, e1, e2, k = self._cut_frame
        else:
            fib = self._fiber_world(P.mean(1)); fib = (fib * np.sign(fib @ fib[0])[:, None]).mean(0)
            fib /= np.linalg.norm(fib) + 1e-30
            k = max(abs(fib @ n), .08)
            e1 = fib - n * (fib @ n)
            if np.linalg.norm(e1) < .15: e1 = self.R0[:, 0] - n * (self.R0[:, 0] @ n)
            e1 /= np.linalg.norm(e1); e2 = np.cross(n, e1)
            self._cut_frame = (n, e1, e2, k)
        return np.c_[(Q @ e1) * k, Q @ e2] / self.cut_tile

    # ------------------------------------------------------------------ per frame
    def compute(self, p):
        """World-space render geometry for node positions p (N,3)."""
        p = np.asarray(p, float)
        sv = self.skin_W @ p; cv = self.cut_W @ p
        out = dict(skin_v=sv, skin_f=self.skin_f, cut_v=cv, cut_f=self.cut_f)
        for k, v, f, B in (('skin', sv, self.skin_f, self.skin_B), ('cut', cv, self.cut_f, self.cut_B)):
            if len(f):
                fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
                vn = B @ fn
            else:
                vn = np.zeros_like(v)
            nn = np.linalg.norm(vn, axis=1, keepdims=True)
            out[k + '_n'] = np.where(nn > 1e-20, vn / np.maximum(nn, 1e-30), [0, 0, 1])
        return out

    def _topo_key(self):
        b = np.asarray(self.t.broken, bool); c = np.asarray(self.t.cross_t, float)
        return hash(b.tobytes()) ^ hash(np.where(b, np.nan_to_num(c, nan=.5), 0).round(6).tobytes())

    def _write(self, name, v, n, f, uv):
        m = self.model; g = self.mesh[name]
        nv, nf = len(v), len(f)
        R, pos = g['R'], g['pos']
        V = np.empty((g['vnum'], 3), np.float32); Nn = np.empty_like(V)
        if nv:
            V[:nv] = (v - pos) @ R; Nn[:nv] = n @ R
            V[nv:] = V[0]; Nn[nv:] = Nn[0]
        else:
            V[:] = (self.Sv.mean(0) - pos) @ R; Nn[:] = [0, 0, 1]
        m.mesh_vert[g['vadr']:g['vadr'] + g['vnum']] = V
        m.mesh_normal[g['nadr']:g['nadr'] + g['nnum']] = Nn
        if uv is not None:
            U = np.zeros((g['tnum'], 2), np.float32); U[:nv] = uv[:nv]
            m.mesh_texcoord[g['tadr']:g['tadr'] + g['tnum']] = U
            Fm = np.zeros((g['fnum'], 3), np.int32); Fm[:nf] = f
            for arr in (m.mesh_face, m.mesh_facenormal, m.mesh_facetexcoord):
                arr[g['fadr']:g['fadr'] + g['fnum']] = Fm

    def refresh(self, p):
        """Update model.mesh_* for node positions p (no GPU upload)."""
        key = self._topo_key(); topo = key != self._key
        if topo:
            try:
                self.rebuild(self.t.broken, self.t.cross_t)
            except Exception as e:                 # never kill a long run over a render glitch
                if self._key is None: raise
                import warnings
                warnings.warn(f'meatrender: rebuild failed, keeping previous topology ({e!r})')
                self.stats['rebuild_errors'] = self.stats.get('rebuild_errors', 0) + 1
                topo = False
            self._key = key
        pk = hash(np.asarray(p, np.float64).tobytes())
        if topo or pk != self._p_key:
            g = self.compute(p)
            self._write(SKIN, g['skin_v'], g['skin_n'], g['skin_f'], self.skin_uv if topo else None)
            self._write(CUT, g['cut_v'], g['cut_n'], g['cut_f'], self.cut_uv if topo else None)
            self._p_key = pk; self._frame_no += 1
            self.last = g
        return self._frame_no

    def update(self, target, p):
        """Refresh the meshes for node positions p and upload them to
        ``target``: a mujoco.Renderer, an MjrContext (its GL context must be
        current), None (model arrays only) or a list of these."""
        fno = self.refresh(p)
        for tg in (target if isinstance(target, (list, tuple)) else [target]):
            if tg is None: continue
            if isinstance(tg, mj.Renderer):
                ctx = tg._mjr_context; gl = tg._gl_context
                if gl is not None: gl.make_current()
            else:
                ctx = tg
            if self._uploaded.get(id(ctx)) == fno: continue
            for name in (SKIN, CUT): mj.mjr_uploadMesh(self.model, ctx, self.mesh[name]['id'])
            self._uploaded[id(ctx)] = fno

    def draw(self, target, p):
        """Same as update(). Accepts a mujoco.Renderer / MjrContext (refresh +
        upload) or an MjvScene / None (refresh model arrays only: the meshes
        are model geoms, so mjv_updateScene already includes them; the GL
        upload then happens in update() or when a new context is created)."""
        if isinstance(target, mj.MjvScene) or target is None:
            self.refresh(p)
        else:
            self.update(target, p)


# --------------------------------------------------------------------------
# synthetic tissue (development / tests / demo until FilletTissue is wired)
# --------------------------------------------------------------------------
class SyntheticFillet:
    """Stand-in exposing the FilletTissue rendering interface, built from
    assets/fillet/fillet_v1.npz with a placement (yaw about z + offset)."""
    def __init__(self, path=None, offset=(.45, 0., .12), yaw=np.pi / 2):
        from . import fillet
        d = fillet.load(path or ROOT / 'assets/fillet/fillet_v1.npz')
        c, s = np.cos(yaw), np.sin(yaw)
        self.R0 = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]]); self.offset = np.asarray(offset, float)
        w = lambda P: P @ self.R0.T + self.offset
        self.local = self.local_rest = d['nodes']; self.rest = w(d['nodes']); self.tets = d['tets']
        T = self.tets
        self.edges = np.unique(np.sort(np.concatenate([T[:, [i, j]] for i, j in PAIRS]), 1), axis=0)
        self.broken = np.zeros(len(self.edges), bool); self.cross_t = np.full(len(self.edges), np.nan)
        self.surf_v_local = d['surf_v']; self.surf_v_rest = w(d['surf_v']); self.surf_f = d['surf_f']
        self.surf_uv = d['surf_uv']; self.surf_top = d['surf_top']
        self.embed_tet = d['embed_tet']; self.embed_w = d['embed_w']
        self.fiber_local = lambda P: np.c_[.25 * P[:, 0] / .04, np.ones(len(P)), 0 * P[:, 0]]

    def to_world(self, P): return np.asarray(P) @ self.R0.T + self.offset
    def dir_world(self, d): return np.asarray(d) @ self.R0.T


def synthetic_cut(t, mode='full', gap=0.03, y_cut=0.0, depth=0.5, opening=None):
    """Synthetic cut of a SyntheticFillet across the long axis at local y=y_cut.
    mode 'none' | 'half' (edges crossing above `depth` of the local thickness
    broken, V-opening of the top) | 'full' (all crossing edges broken, the +y
    side translated by `gap` along local +y). Sets t.broken / t.cross_t and
    returns world node positions p."""
    L = t.local; e = t.edges; y0, y1 = L[e[:, 0], 1], L[e[:, 1], 1]
    cross = (y0 > y_cut) != (y1 > y_cut)            # node exactly on the plane counts as -y side
    tc = np.where(cross, np.clip((y_cut - y0) / np.where(cross, y1 - y0, 1), 0, 1), np.nan)
    Pl = L.copy()
    if mode == 'none':
        t.broken = np.zeros(len(e), bool); t.cross_t = np.full(len(e), np.nan)
    elif mode == 'full':
        t.broken = cross.copy(); t.cross_t = np.where(cross, tc, np.nan)
        Pl[L[:, 1] > y_cut, 1] += gap
    elif mode == 'half':
        zc = L[e[:, 0], 2] + np.nan_to_num(tc) * (L[e[:, 1], 2] - L[e[:, 0], 2])
        zmax = np.interp(y_cut, *_thick_profile(L))
        b = cross & (zc > (1 - depth) * zmax)
        t.broken = b; t.cross_t = np.where(b, tc, np.nan)
        op = gap if opening is None else opening
        zh = (1 - depth) * zmax
        lift = np.clip((L[:, 2] - zh) / max(zmax - zh, 1e-6), 0, None)
        fall = np.exp(-((L[:, 1] - y_cut) / .03) ** 2)
        Pl[:, 1] += np.sign(L[:, 1] - y_cut) * .5 * op * lift * fall
    else:
        raise ValueError(mode)
    return t.to_world(Pl)


def _thick_profile(L, nb=40):
    y = L[:, 1]; bins = np.linspace(y.min(), y.max(), nb + 1); c = .5 * (bins[1:] + bins[:-1])
    z = np.array([L[(y >= a) & (y < b), 2].max() if ((y >= a) & (y < b)).any() else 0 for a, b in zip(bins[:-1], bins[1:])])
    return c, z


def demo_model_xml(t, cams=None, board=True, width=640, height=480):
    """Minimal MJCF with the fillet meshes on a board (tests / demo)."""
    root = ET.Element('mujoco', model='meatrender_demo')
    ET.SubElement(root, 'compiler', angle='radian')
    vis = ET.SubElement(root, 'visual'); ET.SubElement(vis, 'global', offwidth=str(width), offheight=str(height))
    ET.SubElement(vis, 'map', znear='0.001', zfar='10')
    ET.SubElement(vis, 'quality', shadowsize='4096')
    asset = ET.SubElement(root, 'asset'); world = ET.SubElement(root, 'worldbody')
    ET.SubElement(world, 'light', pos='.4 -.4 1.6', dir='0 0 -1', diffuse='.8 .8 .8')
    ET.SubElement(world, 'light', pos='.4 .8 1.2', dir='0 0 -1', diffuse='.5 .5 .5')
    if board:
        z0 = float(np.min(np.asarray(t.surf_v_rest)[:, 2])); c = np.asarray(t.rest).mean(0)
        ET.SubElement(world, 'geom', name='board', type='box', size='.24 .23 .025',
                      pos=fmt([c[0], c[1], z0 - .025]), rgba='.55 .39 .23 1')
    add_to_mjcf(asset, world, t)
    for name, (pos, look, fovy) in (cams or {}).items():
        pos, look = np.asarray(pos, float), np.asarray(look, float)
        z = pos - look; z /= np.linalg.norm(z)
        up = np.array([0, 0, 1.]) if abs(z[2]) < .99 else np.array([0, 1., 0])
        x = np.cross(up, z); x /= np.linalg.norm(x); y = np.cross(z, x)
        ET.SubElement(world, 'camera', name=name, pos=fmt(pos), xyaxes=fmt(np.r_[x, y]), fovy=str(fovy))
    return ET.tostring(root, encoding='unicode')
