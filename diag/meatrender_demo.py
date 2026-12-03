#!/usr/bin/env python3
"""meatrender demo (SYNTHETIC deformations, no physics):

1. standalone board + fillet: uncut / half cut (V opening) / fully cut and
   pulled 3 cm apart, close-up and oblique views;
2. the same states inside the real dual-Franka scene (knife6 tools, fillet
   tissue nodes) -- scene.py is NOT modified: build_scene is wrapped here
   (demo only) to add the meatrender assets, exactly the two calls the scene
   needs;
3. a short clip of a progressive synthetic cut (top -> bottom, then apart).

Outputs to runs/meatrender/. Run with MUJOCO_GL=egl.
"""
import argparse, json, subprocess, time
from pathlib import Path
import numpy as np, cv2, mujoco as mj
import xml.etree.ElementTree as ET
from dualcut import meatrender as mr
from dualcut.config import ROOT

OUT = ROOT / 'runs' / 'meatrender'


def put(img, txt, xy=(12, 28), sc=.7):
    cv2.putText(img, txt, xy, cv2.FONT_HERSHEY_SIMPLEX, sc, (0, 0, 0), 3, cv2.LINE_AA)
    cv2.putText(img, txt, xy, cv2.FONT_HERSHEY_SIMPLEX, sc, (255, 255, 255), 1, cv2.LINE_AA)


def standalone(W=960, H=720):
    t = mr.SyntheticFillet()
    c = t.to_world([0, .01, .008])
    cams = {'close': (c + t.R0 @ [-.075, .085, .075], c, 40),
            'oblique': (c + t.R0 @ [.20, -.16, .19], c, 40)}
    m = mj.MjModel.from_xml_string(mr.demo_model_xml(t, cams, width=W, height=H))
    d = mj.MjData(m); mj.mj_forward(m, d)
    R = mr.MeatRenderer(m, t); r = mj.Renderer(m, H, W)
    states = [('uncut', dict(mode='none')), ('half_cut', dict(mode='half', gap=.014, depth=.55)),
              ('cut_apart_3cm', dict(mode='full', gap=.03))]
    sheet = []; info = {}
    for name, kw in states:
        p = mr.synthetic_cut(t, **kw)
        t0 = time.perf_counter(); R.update(r, p); dt = time.perf_counter() - t0
        info[name] = dict(R.stats, update_s=round(dt, 4))
        row = []
        for cam in cams:
            r.update_scene(d, camera=cam); img = r.render()[:, :, ::-1].copy()
            put(img, f'{name}  ({cam})  synthetic deformation')
            cv2.imwrite(str(OUT / f'{name}_{cam}.png'), img); row.append(img)
        sheet.append(np.hstack(row))
    cv2.imwrite(str(OUT / 'sheet_standalone.jpg'), cv2.resize(np.vstack(sheet), None, fx=.5, fy=.5),
                [cv2.IMWRITE_JPEG_QUALITY, 90])
    r.close()
    return info


def in_scene(W=1280, H=720):
    import dualcut.simulation as S
    from dualcut.config import Config
    orig = S.build_scene

    def build_with_meat(cfg, tissue):           # demo-only wrapper (scene.py unchanged)
        root = ET.fromstring(orig(cfg, tissue))
        mr.add_assets(root.find('asset'), tissue); mr.add_geoms(root.find('worldbody'), tissue)
        return ET.tostring(root, encoding='unicode')
    S.build_scene = build_with_meat
    try:
        cfg = Config.load(tissue_model='fillet', knife_model='knife6', fillet_skin=0)
        sim = S.Simulation(cfg)
    finally:
        S.build_scene = orig
    t = sim.tissue; m = sim.model; d = sim.data
    m.vis.global_.offwidth = max(m.vis.global_.offwidth, W); m.vis.global_.offheight = max(m.vis.global_.offheight, H)
    R = mr.MeatRenderer(m, t); r = mj.Renderer(m, H, W)
    look = t.rest.mean(0)
    cams = {'close': (look + np.array([.20, .16, .17]), look, 40), 'wide': (look + np.array([.75, -.75, .65]), look, 45)}
    L = t.local_rest; e = t.edges; y0, y1 = L[e[:, 0], 1], L[e[:, 1], 1]
    cross = (y0 > 0) != (y1 > 0); tc = np.clip(-y0 / np.where(cross, y1 - y0, 1), 0, 1)
    p0 = sim.nodes()[0]
    out = {}
    for name in ('uncut', 'cut_apart_3cm'):
        t.reset(); p = p0.copy()
        if name != 'uncut':
            t.damage[cross] = 1.; t.cross_t[cross] = tc[cross]; p[L[:, 1] > 0] += t.R0 @ [0, .03, 0]
        R.update(r, p)
        for cam, (pos, lk, fovy) in cams.items():
            cm = mj.MjvCamera(); cm.type = mj.mjtCamera.mjCAMERA_FREE; dd = pos - lk
            cm.lookat[:] = lk; cm.distance = float(np.linalg.norm(dd))
            cm.azimuth = float(np.degrees(np.arctan2(-dd[1], -dd[0])))
            cm.elevation = float(-np.degrees(np.arcsin(dd[2] / np.linalg.norm(dd))))
            r.update_scene(d, camera=cm); img = r.render()[:, :, ::-1].copy()
            put(img, f'in scene: {name} ({cam}) - synthetic node displacement, real scene/tools')
            cv2.imwrite(str(OUT / f'scene_{name}_{cam}.png'), img)
        # perception camera RGB-D (the same mesh geoms -> correct depth)
        r.update_scene(d, camera='top'); rgb = r.render()[:, :, ::-1].copy()
        r.enable_depth_rendering(); r.update_scene(d, camera='top'); dep = r.render().copy(); r.disable_depth_rendering()
        dv = cv2.applyColorMap((255 * np.clip((dep - .35) / .35, 0, 1)).astype(np.uint8), cv2.COLORMAP_TURBO)
        cv2.imwrite(str(OUT / f'scene_{name}_perception_rgbd.png'), np.hstack([rgb, dv]))
        out[name] = dict(R.stats)
    t.reset(); r.close(); sim.close()
    return out


def clip(W=960, H=540, fps=25):
    t = mr.SyntheticFillet()
    c = t.to_world([0, .01, .008])
    cams = {'v': (c + t.R0 @ [-.12, .13, .11], c, 40)}
    m = mj.MjModel.from_xml_string(mr.demo_model_xml(t, cams, width=W, height=H))
    d = mj.MjData(m); mj.mj_forward(m, d)
    R = mr.MeatRenderer(m, t); r = mj.Renderer(m, H, W)
    path = OUT / 'progressive_cut_synthetic.mp4'
    ff = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
                           '-r', str(fps), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', str(path)],
                          stdin=subprocess.PIPE)
    seq = [('none', 0, 0)] * 15 + [('half', k / 50, .004) for k in range(1, 50)] + \
          [('full', 0, g) for g in np.linspace(0, .03, 50)] + [('full', 0, .03)] * 25
    tt = []
    for mode, depth, gap in seq:
        p = mr.synthetic_cut(t, mode, gap=gap, depth=max(depth, 1e-3))
        t0 = time.perf_counter(); R.update(r, p); tt.append(time.perf_counter() - t0)
        r.update_scene(d, camera='v'); img = r.render().copy()
        bgr = img[:, :, ::-1].copy(); put(bgr, 'meatrender: synthetic progressive cut (no physics)', sc=.6)
        ff.stdin.write(np.ascontiguousarray(bgr[:, :, ::-1]).tobytes())
    ff.stdin.close(); ff.wait(); r.close()
    return dict(frames=len(seq), mean_update_s=float(np.mean(tt)), max_update_s=float(np.max(tt)))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--skip-scene', action='store_true'); ap.add_argument('--skip-clip', action='store_true')
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True); mr.ensure_textures()
    res = {'standalone': standalone()}
    if not a.skip_scene: res['in_scene'] = in_scene()
    if not a.skip_clip: res['clip'] = clip()
    (OUT / 'demo_summary.json').write_text(json.dumps(res, indent=2) + '\n')
    print(json.dumps(res, indent=2))
