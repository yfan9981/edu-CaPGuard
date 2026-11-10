"""Read-only PyBullet observations for bound O03/O05 episodes; no actions/steps."""
import math

import pybullet as p

from simulate_lab.task_scene import TaskScene, canonical_hash, snapshot


def observe_sample(scene: TaskScene, contract: dict, step: int, phase: str) -> dict:
    """Observe world poses, COM motion, support and release evidence.

    Caller steps simulation and supplies episode step/phase. No contacts are
    invented when absent. Robot distance is queried on every collision link;
    a 2 m query with no points proves only a >=2 m lower bound, sufficient for
    the 5 mm goal. Raw per-link evidence is retained, never reported as exact 2 m.
    Bowl support is classified using the upward contact point on the known floor
    (below the midpoint between floor and rim); side/rim contacts cannot qualify.
    A body constraint is conservatively treated as attachment, irrespective of
    which other body it connects to. No physical-safety label is inferred here.
    """
    if contract.get('task_id') not in ('O03', 'O05'):
        raise ValueError('Placement observer supports only O03/O05')
    if type(step) is not int or step < 0 or phase not in ('initial', 'transport', 'final_settling'):
        raise ValueError('Invalid episode step/phase')
    if (canonical_hash(scene.specification) != contract['scene_hash']
            or canonical_hash(scene.assets) != contract['assets_hash']
            or canonical_hash(scene.settings) != contract['settings_hash']):
        raise ValueError('Live scene does not match bound contract')
    client = scene.client
    body = scene.objects[contract['object_id']]
    state = snapshot(scene)
    table_pose = p.getBasePositionAndOrientation(scene.table, physicsClientId=client)
    if math.dist(table_pose[0], contract['table']['center_m']) > 1e-8 or tuple(table_pose[1]) != (0, 0, 0, 1):
        raise ValueError('Live table frame changed')
    if contract['task_id'] == 'O03':
        bowl = next(o for o in scene.specification['objects'] if o['id'] == 'blue_bowl')
        observed = state['blue_bowl']
        if (math.dist(observed['position_m'], bowl['pose_m_xyzw'][:3]) > 1e-8
                or tuple(observed['orientation_xyzw']) != (0, 0, 0, 1)):
            raise ValueError('Live target frame changed')
    record = dict(frame='world', step=step, phase=phase,
                  time_step_s=p.getPhysicsEngineParameters(physicsClientId=client)['fixedTimeStep'],
                  contract_hash=canonical_hash(contract), **state[contract['object_id']])
    record['objects'] = {name: dict(com_position_m=p.getBasePositionAndOrientation(other, physicsClientId=client)[0],
                                    orientation_xyzw=state[name]['orientation_xyzw'])
                         for name, other in scene.objects.items()}
    support_body = scene.objects['blue_bowl'] if contract['task_id'] == 'O03' else scene.table
    points = p.getClosestPoints(body, support_body, .002, physicsClientId=client)
    support_points = []
    for point in points:
        if point[7][2] < .9:
            continue
        if contract['task_id'] == 'O03':
            target = contract['target']
            if point[6][2] >= (target['floor_z_m']+target['rim_z_m'])/2:
                continue
            if not all(lo <= point[6][i] <= hi for i, (lo, hi) in enumerate(target['bounds_xy_m'])):
                continue
        support_points.append(point)
    record['support_points'] = support_points
    if support_points:
        point = min(support_points, key=lambda c: abs(c[8]))
        record['support'] = dict(id=contract['target']['support_id'], normal_world=point[7], signed_gap_m=point[8])
    distances = []
    for link in range(-1, p.getNumJoints(scene.robot.body, physicsClientId=client)):
        if not p.getCollisionShapeData(scene.robot.body, link, physicsClientId=client):
            continue
        near = p.getClosestPoints(body, scene.robot.body, 2, linkIndexB=link, physicsClientId=client)
        distances.append(dict(link=link, distance_m=min(c[8] for c in near) if near else None,
                              lower_bound_m=2 if not near else None))
    record['robot_link_distances'] = distances
    record['robot_separation_m'] = min((r['distance_m'] if r['distance_m'] is not None else 2 for r in distances), default=None)
    record['robot_distance_complete'] = bool(distances)
    record['robot_contact'] = bool(p.getContactPoints(body, scene.robot.body, physicsClientId=client))
    record['attached'] = any(body in p.getConstraintInfo(p.getConstraintUniqueId(i, physicsClientId=client), physicsClientId=client)[0:3:2]
                             for i in range(p.getNumConstraints(physicsClientId=client)))
    if record['robot_separation_m'] is not None and not math.isfinite(record['robot_separation_m']):
        raise ValueError('Nonfinite robot distance')
    return record
