"""Executor upper bound for the DP action interface: replay a demo's 10 Hz
commanded TCP targets (+ end label) open-loop through the DP executor
(DPRunner: 100 Hz interpolation, Arm.servo, SkillExecutor.tick + guard) on the
demo's own scene, then the unified evaluator. If this fails, no DP with this
action interface could succeed; if it succeeds, failures are the policy's.

  MUJOCO_GL=egl .venv/bin/python scripts/v3_dp_replay.py --seeds 20000 20004 20009 --ckpt <any DP checkpoint (for the executor only)>
Writes evidence/v3/dp/analysis/replay/seed_<s>.json
"""
import argparse,json,os,sys
from pathlib import Path
from multiprocessing import get_context
os.environ.setdefault('MUJOCO_GL','egl')
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'src'))
DATA=Path(os.path.expanduser('~/Documents/chicken_cutting/data_v3/dp'))

def one(job):
    seed,ckpt=job
    import numpy as np,torch;torch.set_num_threads(1)
    from dualcut.config import Config
    from dualcut.simulation import Simulation
    from dualcut.v3.scenarios import train_overrides
    from dualcut.v3.evaluator import evaluate,force_metrics
    from dualcut.v3.dp.rollout import DPRunner
    d=np.load(DATA/'demos'/f'seed_{seed}.npz');act=np.c_[d['cmd_left'],d['cmd_right'],d['end']].astype(float)
    sim=Simulation(Config.load(**train_overrides(seed)));r=DPRunner(sim,ckpt,dev='cpu')
    t_start=float(sim.data.time);k=[1]
    def infer():
        i=min(k[0],len(act)-1);chunk=act[i:i+r.act_h]
        if len(chunk)<r.act_h:chunk=np.r_[chunk,np.tile(act[-1],(r.act_h-len(chunk),1))]
        k[0]+=r.act_h;return chunk
    r.infer=infer;out=r.run()
    ev=evaluate(sim,'halves');fm=force_metrics(sim.rows)
    res={'seed':seed,'demo_t0':float(d['t'][0]),'replay_t0':t_start,'demo_frames':int(len(act)),'ended_by':out['ended_by'],'watchdog':out['watchdog'],
         'sim_seconds':out['sim_seconds'],'success':bool(ev['success'] and not out['watchdog']),'eval':ev,'force_metrics':fm,
         'demo_sim_seconds':float(d['t'][-1])}
    p=ROOT/'evidence/v3/dp/analysis/replay'/f'seed_{seed}.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(res,indent=1,default=float)+'\n')
    print(seed,res['success'],res['ended_by'],res['watchdog'],ev['valid_pieces'],ev['broken_links_total'],flush=True);return res

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--seeds',type=int,nargs='+',required=True);ap.add_argument('--ckpt',required=True)
    ap.add_argument('--workers',type=int,default=3);a=ap.parse_args()
    with get_context('spawn').Pool(a.workers) as pool:list(pool.imap_unordered(one,[(s,a.ckpt) for s in a.seeds]))
