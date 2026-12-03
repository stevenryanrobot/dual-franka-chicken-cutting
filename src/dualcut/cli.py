import argparse,json,os,sys
from pathlib import Path
from .config import Config,ROOT

def main():
    p=argparse.ArgumentParser(description='Dual Franka cutting simulation prototype');sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('doctor');q=sub.add_parser('run')
    q.add_argument('--config');q.add_argument('--out',default='runs/demo');q.add_argument('--vision',choices=['oracle','rgbd'],default='oracle')
    q.add_argument('--controller',choices=['force','fixed'],default='force');q.add_argument('--planner',choices=['rule','gpt'],default='rule')
    q.add_argument('--seed',type=int);q.add_argument('--video',action='store_true');q.add_argument('--viewer',action='store_true')
    q.add_argument('--dt',type=float);q.add_argument('--jitter',type=float);q.add_argument('--force-noise',type=float)
    b=sub.add_parser('batch');b.add_argument('--config');b.add_argument('--out',default='runs/batch');b.add_argument('--seeds',type=int,default=5)
    b.add_argument('--vision',choices=['oracle','rgbd'],default='oracle');b.add_argument('--jitter',type=float,default=.005)
    b.add_argument('--start-seed',type=int,default=100)
    r=sub.add_parser('report');r.add_argument('root');a=p.parse_args()
    if a.command=='doctor':
        import importlib.util,platform
        print(json.dumps({'python':sys.version,'platform':platform.platform(),'project':str(ROOT),
              'assets_present':(ROOT/'assets/franka_emika_panda/panda.xml').exists(),'MUJOCO_GL':os.getenv('MUJOCO_GL','default'),
              'packages':{x:bool(importlib.util.find_spec(x)) for x in ['mujoco','numpy','cv2','openai','pytest']},
              'api_key_configured':bool(os.getenv('OPENAI_API_KEY')),'model':os.getenv('OPENAI_MODEL')},indent=2));return
    from .run import episode,report
    if a.command=='report':print(report(a.root));return
    if a.command=='run':
        c=Config.load(a.config,seed=a.seed,dt=a.dt,position_jitter=a.jitter,force_noise=a.force_noise)
        summary=episode(c,a.out,a.vision,a.controller,a.planner,a.video,a.viewer)
        print(json.dumps({k:v for k,v in summary.items() if k not in ['events','api_trace']},indent=2))
        if not summary['success']:sys.exit(2)
    else:
        for controller in ['fixed','force']:
            for seed in range(a.start_seed,a.start_seed+a.seeds):
                c=Config.load(a.config,seed=seed,position_jitter=a.jitter)
                episode(c,Path(a.out)/controller/f'seed_{seed:03d}',a.vision,controller)
        result=report(a.out);print(result)
        if result['successes']<result['trials']:sys.exit(2)

if __name__=='__main__':main()
