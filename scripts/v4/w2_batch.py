"""v4_w2: resumable batch of scripted dev episodes. Each line of the list file: task seed tag [extra args...].
Skips episodes whose result.json exists. N parallel workers (each one sim process).
  python scripts/v4/w2_batch.py LIST N"""
import subprocess,sys,os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
WT=Path(__file__).resolve().parents[2];PY=WT.parent/'dual_franka_cutting/.venv/bin/python'
DATA=Path.home()/'Documents/chicken_cutting/data_v4/dev/v4_w2';LOG=DATA/'logs';LOG.mkdir(parents=True,exist_ok=True)
lines=[l.split() for l in open(sys.argv[1]) if l.strip() and not l.startswith('#')];N=int(sys.argv[2])
def run(x):
    task,seed,tag,*extra=x;name=f'S3_{task}_script_seed{seed}{tag}'
    if (DATA/name/'result.json').exists():return name,'exists'
    if (DATA/name).exists():
        import shutil;shutil.rmtree(DATA/name)   # unfinished attempt (no result.json): restart it
    env=dict(os.environ,PYTHONPATH=os.environ.get('W2_SRC',str(WT/'src')),MUJOCO_GL='egl')
    cmd=['systemd-run','--user','--scope','-p','MemoryMax=30G',str(PY),str(WT/'scripts/v4/w2_dev_episode.py'),'--task',task,'--seed',seed,'--tag',tag,*extra]
    with open(LOG/f'{name}.log','w') as f:rc=subprocess.call(cmd,stdout=f,stderr=subprocess.STDOUT,env=env,cwd=WT)
    return name,rc
with ThreadPoolExecutor(N) as ex:
    for name,rc in ex.map(run,lines):print(name,rc,flush=True)
