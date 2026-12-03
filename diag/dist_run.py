import sys,json
from dualcut.config import Config
from dualcut.run import episode
name=sys.argv[1];over=json.loads(sys.argv[2])
s=episode(Config.load(**over),f'runs/dist_{name}','rgbd','force')
print('##',name,json.dumps({'success':s['success'],'failure':s['failure'],'vision_verified':s['vision_verified'],'broken':s['broken_fraction'],'peak':round(s['peak_force_norm_N'],3),'recover':s['recover_log']}))
for e in s['events']:print('  ',round(e['sim_time'],2),e['choice'],e['status'],e['detail'][:150])
