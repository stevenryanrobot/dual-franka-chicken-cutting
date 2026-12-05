"""Supplementary inference-latency benchmark (GPU otherwise idle): DDIM 10
steps, batch 1, inputs = consecutive observation windows of validation demo
30000. Episodes are NOT re-run; this only re-measures latency without the
GPU contention present during some preview episodes.

  .venv/bin/python scripts/v3_dp_latency.py --state <best.pt> --image <best.pt>
"""
import argparse,json,os,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import numpy as np,torch
from dualcut.v3.dp.rollout import load_policy
from dualcut.v3.dp.dataset import demo_arrays,image_tensor

def bench(ck,n=200):
    pol,on,an,meta,_=load_policy(ck);d=demo_arrays(Path(os.path.expanduser('~/Documents/chicken_cutting/data_v3/dp/val_demos/seed_30000.npz')))
    low=on.norm(d['low']);imgs=image_tensor(d['rgb'],d['depth']) if meta['image'] else None;lat=[]
    for k in range(n+10):
        i=1+k%(d['T']-1);t=time.perf_counter()
        L=torch.tensor(low[[i-1,i]][None],device='cuda');I=torch.tensor(imgs[[i-1,i]][None],device='cuda') if imgs is not None else None
        a=pol.sample(L,I)[0].cpu().numpy();torch.cuda.synchronize()
        if k>=10:lat.append(1000*(time.perf_counter()-t))
    lat=np.array(lat);return {'n':n,'latency_ms_mean':float(lat.mean()),'latency_ms_p95':float(np.percentile(lat,95)),'inference_hz':float(1000/lat.mean())}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--state');ap.add_argument('--image');a=ap.parse_args()
    out={'gpu':torch.cuda.get_device_name(0),'note':'DDIM 10 steps, batch 1, includes host->device copy and result copy-back'}
    if a.state:out['DPstate']=bench(a.state)
    if a.image:out['DPimage']=bench(a.image)
    p=ROOT/'evidence/v3/dp_preview/latency_benchmark.json';p.write_text(json.dumps(out,indent=1)+'\n');print(json.dumps(out))
