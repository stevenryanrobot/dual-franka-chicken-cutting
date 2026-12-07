"""Resumable batch of v4_probe_lab cases (skips cases with an output file). <= 7 processes (v4_w1 cap)."""
import subprocess,sys,os,json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
cases=json.load(open(sys.argv[1]));out=Path(sys.argv[2]);out.mkdir(parents=True,exist_ok=True);W=int(sys.argv[3]) if len(sys.argv)>3 else 7
assert W<=7
def run(c):
    name=c['name'];f=out/f'{name}.json'
    if f.exists():return name,'skip'
    cmd=[sys.executable,'scripts/v4_probe_lab.py','--seed',str(c['seed']),'--kind',c.get('kind','normal'),'--out',str(f)+'.tmp','--variants',*c['variants']]+c.get('extra',[])
    r=subprocess.run(cmd,capture_output=True,text=True)
    (out/f'{name}.log').write_text(r.stdout+r.stderr)
    if r.returncode==0 and Path(str(f)+'.tmp').exists():os.rename(str(f)+'.tmp',f);return name,'ok'
    return name,f'rc={r.returncode}'
with ThreadPoolExecutor(W) as ex:
    for name,st in ex.map(run,cases):print(name,st,flush=True)
