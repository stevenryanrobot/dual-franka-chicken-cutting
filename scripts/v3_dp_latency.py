"""Inference-latency benchmark of DP checkpoints (run when the GPU is otherwise
idle): DDIM 10 steps, batch 1, inputs = consecutive observation windows of
validation demo 30000 (horizons / low-dim subset from the checkpoint meta).
Episodes are NOT re-run; in-episode latency is in every result.json (dp{}).

  .venv/bin/python scripts/v3_dp_latency.py --ckpt DPstate=<pt> DPimage=<pt> --out evidence/v3/dp/latency_benchmark.json
"""
import argparse,json,os,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
import numpy as np,torch
from dualcut.v3.dp.rollout import load_policy
from dualcut.v3.dp.dataset import demo_arrays,image_tensor

def bench(ck,n=300):
    pol,on,an,meta,_=load_policy(ck);d=demo_arrays(Path(os.path.expanduser('~/Documents/chicken_cutting/data_v3/dp/val_demos/seed_30000.npz')))
    li=np.asarray(meta.get('low_index',range(36)));H=meta['obs_horizon'];Hi=meta.get('img_horizon') or H
    low=on.norm(d['low'][:,li]);imgs=image_tensor(d['rgb'],d['depth']) if meta['image'] else None;lat=[]
    for k in range(n+10):
        i=H+k%(d['T']-H);t=time.perf_counter()
        L=torch.tensor(low[i-H+1:i+1][None],device='cuda');I=torch.tensor(imgs[i-Hi+1:i+1][None],device='cuda') if imgs is not None else None
        a=pol.sample(L,I)[0].cpu().numpy();torch.cuda.synchronize()
        if k>=10:lat.append(1000*(time.perf_counter()-t))
    lat=np.array(lat);return {'checkpoint':ck,'n':n,'latency_ms_mean':float(lat.mean()),'latency_ms_p95':float(np.percentile(lat,95)),'inference_hz':float(1000/lat.mean())}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--ckpt',nargs='+',required=True);ap.add_argument('--out',required=True);a=ap.parse_args()
    smi=subprocess.run(['nvidia-smi','--query-gpu=utilization.gpu,memory.used','--format=csv,noheader'],capture_output=True,text=True).stdout.strip()
    out={'gpu':torch.cuda.get_device_name(0),'gpu_state_before':smi,'note':'DDIM 10 steps, batch 1, includes host->device copy and result copy-back'}
    for kv in a.ckpt:k,v=kv.split('=',1);out[k]=bench(os.path.expanduser(v))
    Path(a.out).write_text(json.dumps(out,indent=1)+'\n');print(json.dumps(out))
