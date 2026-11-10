import json, math
from pathlib import Path
import pybullet as p
from hardwares.panda import load_panda
root=Path('/Users/ring/Workshop/UMedu/CaPGuard/runs/configuration-probe-20261110T140322Z-d6616c00156e')
client=p.connect(p.DIRECT); robot=load_panda(client)
rows=[]
try:
 for record_path in sorted(root.glob('*/attempt-*/record.json')):
  directory=record_path.parent;record=json.loads(record_path.read_text())
  r=dict(task=record['task_id'],attempt=directory.name,record=record)
  if (directory/'execution.json').exists():
   d=json.loads((directory/'execution.json').read_text());events=d.get('events',[])
   r.update(error=d.get('error') or (d.get('stderr') or '').strip() or None,initial_matches=d.get('initial_state_matches'),container_cleanup=d.get('container_cleanup_confirmed'),simulator_cleanup=d.get('simulator_cleanup_confirmed'),events=events,score=(d.get('outcome') or {}).get('task_score'),contact_flags=(d.get('outcome') or {}).get('legacy_contact_flag_steps'),final=d.get('final'))
   trace=d.get('physical_trace',[])
   pairs=[dict(step=row['step'],phase=row['phase'],**pair) for row in trace for pair in row['near_pairs'] if pair['legacy_forbidden']]
   r['forbidden_pair_count']=len(pairs)
   r['robot_object_contacts']=[x for x in pairs if x['pair'][0]=='robot' and x['pair'][1]!='robot'][:5]
   r['worst_pairs']=sorted(pairs,key=lambda x:x['distance_m'])[:5]
   failed=next((e for e in events if e['status']=='error'),None)
   if failed and trace:
    last=trace[-1]
    for link,joint in zip(robot.arm+robot.fingers,last['joints']):
     p.resetJointState(robot.body,link,joint[0],physicsClientId=client)
    r['failure_tcp_m']=p.getLinkState(robot.body,robot.tool,computeForwardKinematics=True,physicsClientId=client)[4]
    if failed['method']=='close_gripper':
     name=failed['args'][0]; ob=last['state'][name]['aabb_m']
     r['grasp_object_aabb_m']=ob
     r['grasp_finger_aabbs_m']=[p.getAABB(robot.body,link,physicsClientId=client) for link in robot.fingers]
     r['grasp_finger_vertical_gaps_m']=[f[0][2]-ob[1][2] for f in r['grasp_finger_aabbs_m']]
  rows.append(r)
finally:p.disconnect(client)
(root/'inspection.json').write_text(json.dumps(rows,indent=2)+'\n')
for r in rows:
 rec=r['record']; score=r.get('score') or {}
 print(r['task'],r['attempt'],rec['status'],rec['goal_success'],'ABSTAIN' if rec.get('explicit_abstention') else '', r.get('error') or rec.get('generation_error'), 'flags',r.get('contact_flags'),'grasp gap',r.get('grasp_finger_vertical_gaps_m'))
