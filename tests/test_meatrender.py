"""meatrender: cut-aware fillet rendering (synthetic deformations).

Synthetic cut: nodes with local y > 0 are translated +3 cm along local +y,
every link crossing local y = 0 is broken with its crossing parameter."""
import numpy as np
import pytest
import mujoco as mj
from scipy.sparse.csgraph import connected_components
from scipy.sparse import coo_matrix
from dualcut import meatrender as mr

GAP = 0.03


def _build(t, cams=None, w=640, h=480):
    m = mj.MjModel.from_xml_string(mr.demo_model_xml(t, cams or {}, width=w, height=h))
    d = mj.MjData(m); mj.mj_forward(m, d)
    return m, d, mr.MeatRenderer(m, t)


@pytest.fixture(scope='module')
def synth():
    t = mr.SyntheticFillet()
    m, d, R = _build(t)
    return t, m, d, R


def _components(t):
    e = t.edges[~np.asarray(t.broken)]
    n = len(t.rest)
    A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), shape=(n, n))
    return connected_components(A, directed=False)


def _drivers(W):
    W = W.tocsr(); return [W.indices[W.indptr[i]:W.indptr[i + 1]] for i in range(W.shape[0])]


def test_uncut_surface_equals_rest(synth):
    t, m, d, R = synth
    p = mr.synthetic_cut(t, 'none')
    R.refresh(p); g = R.last
    S = len(t.surf_v_rest)
    assert g['skin_v'].shape[0] == S and len(g['skin_f']) == len(t.surf_f)
    assert np.max(np.abs(g['skin_v'] - t.surf_v_rest)) < 1e-9
    assert len(g['cut_f']) == 0
    # follows the physics: any node motion -> plain barycentric interpolation
    rng = np.random.default_rng(0); q = p + rng.normal(0, 2e-3, p.shape)
    g = R.compute(q)
    ref = np.einsum('sk,skd->sd', t.embed_w, q[t.tets[t.embed_tet]])
    assert np.max(np.abs(g['skin_v'] - ref)) < 1e-12


def test_full_cut_no_triangle_across_the_cut(synth):
    t, m, d, R = synth
    p = mr.synthetic_cut(t, 'full', gap=GAP)
    nc, lab = _components(t)
    assert nc == 2
    R.refresh(p); g = R.last
    for W, f in ((R.skin_W, g['skin_f']), (R.cut_W, g['cut_f'])):
        drv = _drivers(W)
        for tri in f:
            comps = set()
            for v in tri: comps |= set(lab[drv[v]].tolist())
            assert len(comps) == 1, f'triangle {tri} driven by both sides'
    # geometric check: no skin / cut triangle spans the 3 cm gap
    for v, f in ((g['skin_v'], g['skin_f']), (g['cut_v'], g['cut_f'])):
        y = ((v - t.offset) @ t.R0)[:, 1][f]
        assert not np.any((y.min(1) < .005) & (y.max(1) > GAP - .005))
    assert R.stats['skin_dropped'] == 0


def test_cut_faces_exist_outward_and_cover_section(synth):
    t, m, d, R = synth
    p = mr.synthetic_cut(t, 'full', gap=GAP)
    R.refresh(p); g = R.last
    v, f = g['cut_v'], g['cut_f']
    assert len(f) > 50
    loc = (v - t.offset) @ t.R0
    P = loc[f]; n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); area = .5 * np.linalg.norm(n, axis=1)
    nn = n / (2 * area[:, None] + 1e-30)
    sideB = P[:, :, 1].mean(1) > GAP / 2           # moved half (material at y > gap)
    # outward = away from the own material: +y on the fixed half, -y on the moved half
    outward = np.where(sideB, -nn[:, 1], nn[:, 1])
    assert area[outward > .5].sum() > .97 * area.sum()
    # each side's cut face covers the cross-section (from the analytic fillet shape)
    from dualcut import fillet
    xs, zs = np.meshgrid(np.linspace(-.045, .045, 360), np.linspace(0, .03, 120))
    sec = fillet.inside(np.c_[xs.ravel(), 0 * xs.ravel(), zs.ravel()]).mean() * .09 * .03
    for s in (False, True):
        a = area[sideB == s].sum()
        assert .9 * sec < a < 1.15 * sec, (s, a, sec)
    # cut points lie on the cut plane of their side
    yA = loc[np.unique(f[~sideB])][:, 1]; yB = loc[np.unique(f[sideB])][:, 1] - GAP
    assert np.abs(yA).max() < 1e-3 and np.abs(yB).max() < 1e-3


def _cam_project(m, d, cam, P, w, h):
    cid = m.camera(cam).id
    pos = d.cam_xpos[cid]; Rm = d.cam_xmat[cid].reshape(3, 3)
    c = (P - pos) @ Rm                                    # camera frame (x right, y up, -z forward)
    f = .5 * h / np.tan(np.radians(m.cam_fovy[cid]) / 2)
    z = -c[:, 2]
    return np.c_[w / 2 + f * c[:, 0] / z, h / 2 - f * c[:, 1] / z], z


def test_rendered_depth_and_colour():
    import cv2
    t = mr.SyntheticFillet()
    c0 = t.rest.mean(0)
    cams = {'top': (c0 + [0, 0, .40], c0, 45),
            'cutview': (t.to_world([0, GAP + .07, .045]), t.to_world([0, GAP, .008]), 40)}
    W, H = 640, 480
    m, d, R = _build(t, cams, W, H)
    p = mr.synthetic_cut(t, 'full', gap=GAP)
    r = mj.Renderer(m, H, W)
    r.update_scene(d, camera='top'); r.render()           # context already holds the placeholder mesh
    R.draw(r, p)                                          # the call Simulation.render() uses
    # model arrays hold the geometry (in the geom frame)
    g = R.last; gi = m.geom('meat_skin').id; mi = m.mesh('meat_skin').id
    Rg = mr._quat_mat(m.geom_quat[gi]); a = m.mesh_vertadr[mi]
    mv = m.mesh_vert[a:a + len(g['skin_v'])] @ Rg.T + m.geom_pos[gi]
    assert np.max(np.abs(mv - g['skin_v'])) < 1e-6
    r.enable_depth_rendering(); r.update_scene(d, camera='top'); depth = r.render().copy()
    r.disable_depth_rendering()
    board_z = float(np.min(t.surf_v_rest[:, 2]))
    uv, z = _cam_project(m, d, 'top', np.array([[c0[0], c0[1], board_z]]), W, H)
    board_depth = z[0]
    meat = depth < board_depth - 1.5e-3
    # expected silhouette: rasterise the deformed skin triangles
    sv, sf = g['skin_v'], g['skin_f']
    uvs, _ = _cam_project(m, d, 'top', sv, W, H)
    exp = np.zeros((H, W), np.uint8)
    for tri in sf:
        cv2.fillPoly(exp, [np.round(uvs[tri] * 8).astype(np.int32)], 1, shift=3)
    exp = exp.astype(bool)
    iou = (meat & exp).sum() / (meat | exp).sum()
    assert iou > .95, iou
    # depth of visible top-surface vertices
    top = np.nonzero(t.surf_top)[0]
    pu, pz = _cam_project(m, d, 'top', sv[top], W, H)
    ui = np.round(pu).astype(int); ok = (ui[:, 0] >= 0) & (ui[:, 0] < W) & (ui[:, 1] >= 0) & (ui[:, 1] < H)
    inner = cv2.erode(meat.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)   # off the silhouette
    ok[ok] &= inner[ui[ok, 1], ui[ok, 0]]
    assert ok.sum() > 1000
    err = np.abs(depth[ui[ok, 1], ui[ok, 0]] - pz[ok])
    assert np.median(err) < 5e-4 and np.percentile(err, 95) < 1.5e-3
    # the gap is open: board visible along the cut line (no stretched triangles)
    xs = np.linspace(-.02, .02, 21)
    gp = t.to_world(np.c_[xs, np.full_like(xs, GAP / 2), np.zeros_like(xs)])
    gp[:, 2] = board_z
    gu, _ = _cam_project(m, d, 'top', gp, W, H); gu = np.round(gu).astype(int)
    assert np.all(np.abs(depth[gu[:, 1], gu[:, 0]] - board_depth) < 1.5e-3)
    # cut face visible from the cut side and meat-coloured
    r.enable_segmentation_rendering(); r.update_scene(d, camera='cutview'); seg = r.render().copy()
    r.disable_segmentation_rendering()
    r.update_scene(d, camera='cutview'); rgb = r.render().copy().astype(float)
    cut = (seg[:, :, 0] == m.geom('meat_cut').id) & (seg[:, :, 1] == int(mj.mjtObj.mjOBJ_GEOM))
    assert cut.sum() > 2000
    col = rgb[cut].mean(0)
    assert col[0] > 110 and col[0] > 1.2 * col[1] and col[0] > 1.15 * col[2], col


def test_half_cut_and_rest_again(synth):
    t, m, d, R = synth
    p = mr.synthetic_cut(t, 'half', gap=.012)
    R.refresh(p); g = R.last
    assert R.stats['split_tets'] > 10 and len(g['cut_f']) > 20
    assert np.isfinite(g['skin_v']).all() and np.isfinite(g['cut_v']).all()
    p = mr.synthetic_cut(t, 'none'); R.refresh(p)
    assert np.max(np.abs(R.last['skin_v'] - t.surf_v_rest)) < 1e-9 and len(R.last['cut_f']) == 0


def test_fillet_tissue_interface():
    """Works on the real FilletTissue object (per-edge fibre field etc.)."""
    from dualcut.config import Config
    from dualcut.fillet_tissue import FilletTissue
    t = FilletTissue(Config.load(tissue_model='fillet'))
    m, d, R = _build(t)
    p = t.rest.copy(); R.refresh(p)
    assert np.max(np.abs(R.last['skin_v'] - t.surf_v_rest)) < 1e-9
    # emulate a cut through the middle across the fibres
    L = t.local_rest; e = t.edges; y0, y1 = L[e[:, 0], 1], L[e[:, 1], 1]
    cross = (y0 > 0) != (y1 > 0)
    t.damage[cross] = 1.; t.cross_t[cross] = np.clip(-y0[cross] / (y1[cross] - y0[cross]), 0, 1)
    q = p.copy(); q[L[:, 1] > 0] += t.R0 @ [0, GAP, 0]
    R.refresh(q)
    assert R.stats['split_tets'] > 50 and len(R.last['cut_f']) > 50
    t.reset()


def test_random_damage_patterns_never_bridge_components(synth):
    """Irregular damage (random links, oblique partial planes): rebuild never
    fails and no rendered triangle mixes two unbroken-graph components."""
    t, m, d, R = synth
    rng = np.random.default_rng(3); E = len(t.edges)
    for it in range(8):
        if it % 2 == 0:
            b = rng.random(E) < rng.uniform(.05, .4)
        else:
            nrm = rng.normal(size=3); nrm /= np.linalg.norm(nrm)
            s = (t.local - rng.uniform([-.02, -.05, 0], [.02, .06, .02])) @ nrm > 0
            b = (s[t.edges[:, 0]] != s[t.edges[:, 1]]) & (rng.random(E) < .8)
        t.broken = b; t.cross_t = np.where(b, rng.uniform(0, 1, E), np.nan)
        nc, lab = _components(t)
        p = t.rest.copy()
        for c in range(nc): p[lab == c] += rng.normal(0, .01, 3)
        R.refresh(p); g = R.last
        assert np.isfinite(g['skin_v']).all() and np.isfinite(g['cut_v']).all()
        for W, f in ((R.skin_W, g['skin_f']), (R.cut_W, g['cut_f'])):
            drv = _drivers(W)
            for tri in f:
                assert len(set(np.concatenate([lab[drv[v]] for v in tri]).tolist())) == 1
    mr.synthetic_cut(t, 'none')
