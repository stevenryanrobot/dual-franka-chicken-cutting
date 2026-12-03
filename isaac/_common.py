"""Shared helpers for isaac/stage*.py (run via isaac/run_isaac.sh)."""
import json, os, sys, time, platform, subprocess
from pathlib import Path
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = HERE / 'results'
sys.path.insert(0, str(ROOT / 'src'))


def start_app(headless=True):
    from isaacsim import SimulationApp
    app = SimulationApp({'headless': headless, 'renderer': 'RayTracedLighting'})
    return app


def isaac_version():
    try:
        return (Path.home() / 'isaacsim/VERSION').read_text().strip()
    except Exception:
        return 'unknown'


def provenance(cfg=None):
    d = {'isaac_sim': isaac_version(), 'python': platform.python_version(),
         'git_head': subprocess.run(['git', '-C', str(ROOT), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip(),
         'argv': sys.argv, 'utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}
    if cfg is not None:
        d['config'] = cfg.dump(); d['config_sha256'] = cfg.digest()
    import hashlib
    for f in ('skills.py', 'vision.py', 'control.py', 'fillet_tissue.py', 'agent.py', 'tools.py', 'meatrender.py', 'scene.py', 'config.py', 'simulation.py'):
        d[f'sha256_{f}'] = hashlib.sha256((ROOT / 'src/dualcut' / f).read_bytes()).hexdigest()
    d['git_dirty_src'] = subprocess.run(['git', '-C', str(ROOT), 'status', '--porcelain', 'src'], capture_output=True, text=True).stdout.split('\n')
    return d


def _clean(o):
    import numpy as np
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    if isinstance(o, float) and (o != o or o in (float('inf'), float('-inf'))):
        return str(o)
    return o


def write_result(name, obj):
    RESULTS.mkdir(parents=True, exist_ok=True)
    path = RESULTS / f'{name}.json'
    path.write_text(json.dumps(_clean(obj), indent=2, ensure_ascii=False) + '\n')
    print('W1RESULT', path, 'status=', obj.get('status'), flush=True)
    return path


def log(*a):
    print('W1|', *a, flush=True)
