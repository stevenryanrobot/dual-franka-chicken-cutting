"""v3 preview: SM (RulePlanner) / AG (GPTPlannerV3) skill episodes on the two
preview scenes. Output: evidence/v3/preview/<SM|AG>_<P1_normal|P2_slip>/.

  source ~/.config/openai.env; export OPENAI_MODEL=gpt-6.2-sol   # AG only
  systemd-run --user --scope -p MemoryMax=30G .venv/bin/python scripts/v3_preview_skill.py --planner rule --scene P1_normal
"""
import argparse,json,os,sys
from pathlib import Path
os.environ.setdefault('MUJOCO_GL','egl')
from dualcut.v3.scenarios import train_overrides,s2_overrides
from dualcut.v3.skill_episode import run_skill_episode

SCENES={'P1_normal':('normal',lambda:train_overrides(40100)),'P2_slip':('slip_push',lambda:s2_overrides('slip_push',40101))}
ROOT=Path(__file__).resolve().parents[1]/'evidence/v3/preview'

def main():
    a=argparse.ArgumentParser();a.add_argument('--planner',choices=['rule','gpt'],required=True)
    a.add_argument('--scene',choices=list(SCENES),required=True);a.add_argument('--out',default=None);a=a.parse_args()
    kind,ov=SCENES[a.scene];m={'rule':'SM','gpt':'AG'}[a.planner]
    out=Path(a.out) if a.out else ROOT/f'{m}_{a.scene}'
    if (out/'result.json').exists():sys.exit(f'{out} already has a result; move it to superseded_* first')
    r=run_skill_episode(ov(),out,planner=a.planner,suite='preview',scenario_kind=kind,instruction_id='halves')
    keys=('method','scenario_kind','seed','success','failure_reason','sim_seconds','wall_seconds','peak_knife_force_N','recoveries')
    print(json.dumps({k:r.get(k) for k in keys}|({'gpt':r['gpt']} if 'gpt' in r else {}),indent=1,ensure_ascii=False))

if __name__=='__main__':main()
