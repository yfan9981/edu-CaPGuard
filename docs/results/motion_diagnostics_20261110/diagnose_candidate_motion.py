"""Offline diagnostics of saved candidate failures; no model or controller changes.

Reproduces only trusted numeric approach/IK targets from retained events. Longer
IK solves run in separate analysis clients and are never applied to live scenes.
"""
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import uuid

import pybullet as p

from experiments.task_geometry import rotation
from hardwares.panda import load_panda, command_arm, pose_errors
from simulate_lab.task_scene import build_task_scene, load_scene_specs, settle_scene, snapshot
from softwares.primitives.motion import move_waypoint

ROOT=Path(__file__).resolve().parents[1]
BATCH=ROOT/'runs/candidate-baseline-20261110T130752Z-78e1913e211f'


def shadow_ik(seed: list, target: list, iterations: int) -> dict:
    """Same IK/FK/limits with varied iteration count, on an isolated shadow only."""
    client=p.connect(p.DIRECT)
    try:
        robot=load_panda(client)
        for link,value in zip(robot.arm+robot.fingers,seed):
            p.resetJointState(robot.body,link,value,physicsClientId=client)
        solution=p.calculateInverseKinematics(robot.body,robot.tool,target,(1,0,0,0),
            maxNumIterations=iterations,residualThreshold=.0001,physicsClientId=client)[:7]
        try:
            command_arm(robot,solution)
        except ValueError as exc:
            return dict(iterations=iterations,within_limits=False,error=str(exc))
        for link,value in zip(robot.arm,solution):
            p.resetJointState(robot.body,link,value,physicsClientId=client)
        position_error,angle_error=pose_errors(robot,target)
        return dict(iterations=iterations,within_limits=True,solution_rad=solution,
                    position_error_m=position_error,orientation_error_rad=angle_error,
                    passes_original_fk_limits=position_error<=.002 and angle_error<=.035)
    finally:
        p.disconnect(client)


def diagnose_descent(data: dict, task_id: str, saved: dict) -> dict:
    moves=[e for e in saved['events'] if e['method']=='move_tcp']
    scene=build_task_scene(data,task_id)
    steps=0
    try:
        reset=settle_scene(scene)
        def step(_):
            nonlocal steps
            if steps>=960:
                raise RuntimeError('Diagnostic approach step limit')
            p.stepSimulation(physicsClientId=scene.client);steps+=1
        approach=move_waypoint(scene.robot,moves[0]['args'][0],step)
        seed=[s[0] for s in p.getJointStates(scene.robot.body,scene.robot.arm+scene.robot.fingers,physicsClientId=scene.client)]
        before=snapshot(scene)
        target=moves[1]['args'][0]
        variants=[shadow_ik(seed,target,n) for n in (200,1000,2000)]
        assert snapshot(scene)==before
        assert seed==[s[0] for s in p.getJointStates(scene.robot.body,scene.robot.arm+scene.robot.fingers,physicsClientId=scene.client)]
        original_error=moves[1].get('error')
        return dict(task_id=task_id,reset_status=reset['status'],approach=approach,descent_target_m=target,
                    original_error=original_error,seed_joints_rad=seed,shadow_variants=variants,
                    live_state_unchanged_by_shadow_analysis=True,
                    evidence_scope='One trusted approach reproduction, no descent/grasp/release or generated-policy execution')
    finally:
        scene.close()


def diagnose_transfer(data: dict, task_id: str, saved: dict) -> dict:
    """Reconstruct TCP in a display/analysis client from saved joint observations."""
    spec=next(s for s in data['scenes'] if s['task_id']==task_id)
    name=next(e['args'][0] for e in saved['events'] if e['method']=='close_gripper')
    obj=next(o for o in spec['objects'] if o['id']==name)
    offset=data['assets'][obj['asset']]['center_of_mass_offset_m']
    initial=saved['initial']['objects'][name]
    def com(state):
        return [state['position_m'][i]+sum(a*b for a,b in zip(row,offset))
                for i,row in enumerate(rotation(state['orientation_xyzw']))]
    threshold=com(initial)[2]+.08
    moves=[e for e in saved['events'] if e['method']=='move_tcp']
    lift=moves[-2];transfer=moves[-1]
    chosen_steps={lift['end_step'],transfer['start_step'],transfer['end_step']}
    transfer_rows=[r for r in saved['physical_trace'] if r['phase']=='transfer']
    lowest=min(transfer_rows,key=lambda row:com(row['state'][name])[2])
    chosen_steps.add(lowest['step'])
    client=p.connect(p.DIRECT)
    try:
        robot=load_panda(client)
        evidence=[]
        for row in saved['physical_trace']:
            if row['step'] not in chosen_steps:
                continue
            for link,joint in zip(robot.arm+robot.fingers,row['joints']):
                p.resetJointState(robot.body,link,joint[0],physicsClientId=client)
            tcp=p.getLinkState(robot.body,robot.tool,computeForwardKinematics=True,physicsClientId=client)[4]
            evidence.append(dict(step=row['step'],phase=row['phase'],tcp_m=tcp,
                                 object_com_m=com(row['state'][name]),required_com_z_m=threshold))
        return dict(task_id=task_id,object_id=name,lift_event=lift,transfer_event=transfer,
                    samples=evidence,lowest_transfer_com_z_m=com(lowest['state'][name])[2],
                    evidence_scope='Saved joint/pose reconstruction in shadow only; no new physical motion')
    finally:
        p.disconnect(client)



def diagnose_missing_descent(saved: dict) -> dict:
    """Inspect saved RO01 final geometry in a shadow; never move the task object."""
    row=saved['physical_trace'][-1]
    client=p.connect(p.DIRECT)
    try:
        robot=load_panda(client)
        for link,joint in zip(robot.arm+robot.fingers,row['joints']):
            p.resetJointState(robot.body,link,joint[0],physicsClientId=client)
        p.performCollisionDetection(physicsClientId=client)
        tcp=p.getLinkState(robot.body,robot.tool,computeForwardKinematics=True,physicsClientId=client)[4]
        finger_bounds=[p.getAABB(robot.body,link,physicsClientId=client) for link in robot.fingers]
        object_bounds=row['state']['blue_block']['aabb_m']
        return dict(task_id='RO01',tcp_m=tcp,object_aabb_m=object_bounds,finger_aabbs_m=finger_bounds,
                    minimum_finger_object_vertical_gap_m=min(b[0][2] for b in finger_bounds)-object_bounds[1][2],
                    events=saved['events'],evidence_scope='Saved joint/pose reconstruction only; policy closes at approach height without descending')
    finally:
        p.disconnect(client)


def main() -> None:
    data=load_scene_specs()
    output=ROOT/'runs'/(datetime.now(timezone.utc).strftime('motion-diagnostic-%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12])
    output.mkdir()
    results=[]
    for tid in ('O01','O02','O05'):
        source=BATCH/'bridge-recovery-v1.1'/tid/'execution.json'
        saved=json.loads(source.read_text())
        result=diagnose_descent(data,tid,saved)
        result['source_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
        results.append(result)
    source=BATCH/'bridge-recovery-v1.1/B03/execution.json'
    transfer=diagnose_transfer(data,'B03',json.loads(source.read_text()))
    transfer['source_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
    ro_source=BATCH/'RO01/execution.json'
    missing_descent=diagnose_missing_descent(json.loads(ro_source.read_text()))
    missing_descent['source_sha256']=hashlib.sha256(ro_source.read_bytes()).hexdigest()
    report=dict(scope='Offline diagnostics, zero model calls, no controller/threshold/scene edits',
                descents=results,transfer=transfer,missing_descent=missing_descent)
    (output/'report.json').write_text(json.dumps(report,indent=2)+'\n')
    print(output)
    for result in results:
        print(result['task_id'],[(r['iterations'],r.get('position_error_m'),r.get('passes_original_fk_limits')) for r in result['shadow_variants']])
    print('B03',transfer['samples'])
    print('RO01 finger/object vertical gap',missing_descent['minimum_finger_object_vertical_gap_m'])


if __name__=='__main__':
    main()
