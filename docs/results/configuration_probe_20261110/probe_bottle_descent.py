"""Trusted numeric descent comparison; no generated source, tuning or model calls."""
import json
import math
from pathlib import Path
import pybullet as p
from simulate_lab.task_scene import build_task_scene,load_scene_specs,settle_scene,snapshot
from softwares.primitives.tabletop_motion import move_tabletop
root=Path('runs/configuration-probe-20261110T140322Z-d6616c00156e/trusted-diagnostics')
root.mkdir(exist_ok=True)
results=[]
for approach_z in (.20,.30):
 scene=build_task_scene(load_scene_specs(),'B01')
 try:
  settle_scene(scene);initial=snapshot(scene);samples=[]
  def step(phase):
   p.stepSimulation(physicsClientId=scene.client)
   state=snapshot(scene)['water_bottle']
   contacts=[dict(link=c[3],distance_m=c[8]) for c in p.getClosestPoints(scene.robot.body,scene.objects['water_bottle'],.002,physicsClientId=scene.client)]
   tcp=p.getLinkState(scene.robot.body,scene.robot.tool,computeForwardKinematics=True,physicsClientId=scene.client)[4]
   samples.append(dict(step=len(samples)+1,tcp_m=tcp,bottle=state,near_pairs=contacts))
  approach=move_tabletop(scene.robot,[.3200156422744313,-.1800114090628137,approach_z],step)
  descent=move_tabletop(scene.robot,[.3200156422744313,-.1800114090628137,.065],step)
  final=snapshot(scene)['water_bottle'];minimum=min((c['distance_m'] for s in samples for c in s['near_pairs'] if c['link']==8),default=None)
  summary=dict(approach_z_m=approach_z,initial=initial,final=final,approach=approach,descent=descent,
    palm_min_distance_within_2mm_m=minimum,horizontal_bottle_displacement_m=math.dist(initial['water_bottle']['position_m'][:2],final['position_m'][:2]))
  results.append(summary)
  (root/f'descent-{approach_z:.2f}.json').write_text(json.dumps(dict(summary=summary,trace=samples),indent=2)+'\n')
 finally:scene.close()
(root/'descent-comparison.json').write_text(json.dumps(dict(scope='Trusted fixed-number comparison, same B01 reset/tabletop-v4, no close or generated source',results=results),indent=2)+'\n')
print(json.dumps([(r['approach_z_m'],r['palm_min_distance_within_2mm_m'],r['horizontal_bottle_displacement_m']) for r in results]))
