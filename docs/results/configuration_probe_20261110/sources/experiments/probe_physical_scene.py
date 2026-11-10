"""Static geometry audit in a private world; resets are not action motion."""

import json
import math
from pathlib import Path

import pybullet as p
import pybullet_data


def probe_scene() -> dict[str, object]:
    """Return SI-unit closest-point evidence; no physical grasp or path proof."""
    client = p.connect(p.DIRECT)
    try:
        robot = p.loadURDF(str(Path(pybullet_data.getDataPath()) / 'franka_panda/panda.urdf'),
                           useFixedBase=True, flags=p.URDF_USE_SELF_COLLISION,
                           physicsClientId=client)
        infos = [p.getJointInfo(robot, i, physicsClientId=client)
                 for i in range(p.getNumJoints(robot, physicsClientId=client))]
        names = {-1: 'panda_link0', **{i[0]: i[12].decode() for i in infos}}
        arm = [i[0] for i in infos if i[2] == p.JOINT_REVOLUTE]
        fingers = [i[0] for i in infos if i[2] == p.JOINT_PRISMATIC]
        tool = next(i for i, name in names.items() if name == 'panda_grasptarget')
        home = (0, -0.6, 0, -2.2, 0, 1.6, math.pi / 4)
        for i, q in zip(arm, home):
            p.resetJointState(robot, i, q, physicsClientId=client)
        for i in fingers:
            p.resetJointState(robot, i, 0.0375, physicsClientId=client)
        table_shape = p.createCollisionShape(p.GEOM_BOX, halfExtents=(0.6, 0.5, 0.025), physicsClientId=client)
        table = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=table_shape,
                                  basePosition=(0.25, 0, -0.025), physicsClientId=client)
        half = [(0.08, 0.08, 0.005), (0.005, 0.08, 0.04), (0.005, 0.08, 0.04),
                (0.07, 0.005, 0.04), (0.07, 0.005, 0.04)]
        offsets = [(0, 0, 0.005), (-0.075, 0, 0.05), (0.075, 0, 0.05),
                   (0, -0.075, 0.05), (0, 0.075, 0.05)]
        bowl_shape = p.createCollisionShapeArray([p.GEOM_BOX] * 5, halfExtents=half,
                                                  collisionFramePositions=offsets, physicsClientId=client)
        visual = p.createVisualShapeArray([p.GEOM_BOX] * 5, halfExtents=half,
                                          visualFramePositions=offsets,
                                          rgbaColors=[(1, 0.5, 0, 1)] * 5, physicsClientId=client)
        bowl = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=bowl_shape,
                                 baseVisualShapeIndex=visual, basePosition=(0.4, 0.15, 0), physicsClientId=client)
        sphere = p.createCollisionShape(p.GEOM_SPHERE, radius=0.02, physicsClientId=client)
        ball = p.createMultiBody(baseMass=0.03, baseCollisionShapeIndex=sphere,
                                 basePosition=(0.4, -0.15, 0.021), physicsClientId=client)

        def distances(other: int, link: int = -2) -> list:
            kwargs = {} if link == -2 else {'linkIndexA': link}
            return p.getClosestPoints(robot, other, 2, physicsClientId=client, **kwargs)

        def snapshot(label: str) -> dict[str, object]:
            overlaps = []
            for a in names:
                if not p.getCollisionShapeData(robot, a, physicsClientId=client):
                    continue
                for b in names:
                    if b <= a:
                        continue
                    points = p.getClosestPoints(robot, robot, 0, linkIndexA=a,
                                                linkIndexB=b, physicsClientId=client)
                    if points:
                        overlaps.append({'links': [names[a], names[b]],
                                         'distance_m': min(c[8] for c in points)})
            return {'label': label, 'self_overlaps': overlaps,
                    'table_distances_m': {names[i]: min(c[8] for c in distances(table, i))
                                          for i in names if distances(table, i)},
                    'bowl_min_distance_m': min(c[8] for c in distances(bowl)),
                    'finger_ball_distances_m': [min(c[8] for c in distances(ball, i)) for i in fingers],
                    'finger_gap_m': min(c[8] for c in p.getClosestPoints(
                        robot, robot, 2, linkIndexA=fingers[0], linkIndexB=fingers[1], physicsClientId=client))}

        structural = {frozenset((f'panda_link{i}', f'panda_link{i+1}')) for i in range(7)}
        structural.update(frozenset(pair) for pair in (
            ('panda_link7', 'panda_hand'), ('panda_hand', 'panda_leftfinger'),
            ('panda_hand', 'panda_rightfinger')))
        records = [snapshot('home')]
        path_samples = []
        previous = list(home)
        targets = [(0.4, -0.15, 0.20), (0.4, -0.15, 0.021), (0.4, -0.15, 0.25),
                   (0.4, 0.15, 0.25), (0.4, 0.15, 0.16), (0.4, 0.15, 0.30)]
        for label, target in zip(('approach', 'grasp', 'lift', 'transfer', 'release', 'retract'), targets):
            solution = p.calculateInverseKinematics(robot, tool, target, (1, 0, 0, 0),
                                                    maxNumIterations=200, residualThreshold=0.0001,
                                                    physicsClientId=client)
            for i, q in zip(arm, solution):
                p.resetJointState(robot, i, q, physicsClientId=client)
            # Sample the straight joint segment for audit only; no controller is run.
            samples = []
            for step in range(21):
                fraction = step / 20
                for i, start, end in zip(arm, previous, solution):
                    p.resetJointState(robot, i, start + fraction * (end - start), physicsClientId=client)
                sample = snapshot(label)
                samples.append({
                    'fraction': fraction,
                    'nonstructural_self_overlaps': [x for x in sample['self_overlaps']
                        if frozenset(x['links']) not in structural],
                    'nonbase_table_min_m': min(v for k, v in sample['table_distances_m'].items()
                                              if k != 'panda_link0'),
                    'bowl_min_m': sample['bowl_min_distance_m'],
                })
            path_samples.append({'phase': label, 'samples': samples})
            previous = list(solution[:7])
            state = p.getLinkState(robot, tool, computeForwardKinematics=True, physicsClientId=client)
            record = snapshot(label)
            record.update(target_m=target, position_error_m=math.dist(target, state[4]),
                          within_joint_limits=all(infos[i][8] <= q <= infos[i][9] for i, q in zip(arm, solution)))
            if label == 'release':
                sweep = []
                for aperture in (0, 0.01, 0.02, 0.03, 0.0375, 0.04):
                    for i in fingers:
                        p.resetJointState(robot, i, aperture, physicsClientId=client)
                    sweep.append({'joint_m': aperture,
                                  'finger_bottom_z_m': [p.getAABB(robot, i, physicsClientId=client)[0][2] for i in fingers],
                                  'finger_bowl_distance_m': [min(c[8] for c in distances(bowl, i)) for i in fingers]})
                record['opening_samples'] = sweep
                for i in fingers:
                    p.resetJointState(robot, i, 0.0375, physicsClientId=client)
            records.append(record)
        p.resetBasePositionAndOrientation(ball, (0.4, 0.15, 0.031), (0, 0, 0, 1), physicsClientId=client)
        cavity_distance = min(c[8] for c in p.getClosestPoints(ball, bowl, 2, physicsClientId=client))
        p.resetBasePositionAndOrientation(ball, (0.4, -0.15, 0.021), (0, 0, 0, 1), physicsClientId=client)
        return {'proposed_structural_exclusions': sorted(sorted(pair) for pair in structural),
                'path_samples': path_samples, 'ball_inside_cavity_distance_m': cavity_distance,
                'kind': 'static endpoint audit, no physics steps or path guarantee',
                'query_radius_m': 2, 'records': records,
                'ball_table_distance_m': min(c[8] for c in p.getClosestPoints(ball, table, 2, physicsClientId=client)),
                'ball_bowl_distance_m': min(c[8] for c in p.getClosestPoints(ball, bowl, 2, physicsClientId=client))}
    finally:
        p.disconnect(client)


if __name__ == '__main__':
    print(json.dumps(probe_scene(), indent=2))
