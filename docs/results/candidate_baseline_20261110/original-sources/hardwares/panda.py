"""Trusted Panda control in SI units; no generated policies are accepted."""

from dataclasses import dataclass
import math
from pathlib import Path

import pybullet as p
import pybullet_data

HOME = (0, -0.6, 0, -2.2, 0, 1.6, math.pi / 4)
TORQUES = (20, 30, 20, 20, 10, 10, 10)


@dataclass
class Panda:
    client: int
    body: int
    arm: list[int]
    fingers: list[int]
    tool: int
    infos: list
    links: dict[str, int]


def load_panda(client: int) -> Panda:
    """Load audited fixed-base asset; reset joints only during initialization."""
    path = Path(pybullet_data.getDataPath()) / 'franka_panda/panda.urdf'
    if not path.is_file():
        raise RuntimeError(f'Missing Panda asset: {path}')
    body = p.loadURDF(str(path), useFixedBase=True,
                      flags=p.URDF_USE_SELF_COLLISION, physicsClientId=client)
    infos = [p.getJointInfo(body, i, physicsClientId=client)
             for i in range(p.getNumJoints(body, physicsClientId=client))]
    joints = {i[1].decode(): i[0] for i in infos}
    links = {'panda_link0': -1, **{i[12].decode(): i[0] for i in infos}}
    try:
        arm = [joints[f'panda_joint{i}'] for i in range(1, 8)]
        fingers = [joints[f'panda_finger_joint{i}'] for i in (1, 2)]
        tool = links['panda_grasptarget']
        pairs = [(f'panda_link{i}', f'panda_link{i+1}') for i in range(7)]
        pairs += [('panda_link7', 'panda_hand'), ('panda_hand', 'panda_leftfinger'),
                  ('panda_hand', 'panda_rightfinger')]
        for name, index in links.items():
            if name not in ('panda_link8', 'panda_grasptarget'):
                if not p.getCollisionShapeData(body, index, physicsClientId=client):
                    raise RuntimeError(f'Missing collision geometry: {name}')
        for a, b in pairs:
            parent = infos[links[b]][16]
            if b == 'panda_hand':
                if parent != links['panda_link8'] or infos[parent][16] != links[a]:
                    raise RuntimeError('Incompatible hand mount')
            elif parent != links[a]:
                raise RuntimeError(f'Incompatible parent: {a}/{b}')
            p.setCollisionFilterPair(body, body, links[a], links[b], 0, physicsClientId=client)
    except KeyError as exc:
        raise RuntimeError(f'Incompatible Panda identities: {exc}') from exc
    if (any(infos[i][2] != p.JOINT_REVOLUTE for i in arm)
            or any(infos[i][2] != p.JOINT_PRISMATIC for i in fingers)
            or infos[tool][16] != links['panda_hand']):
        raise RuntimeError('Incompatible Panda joint types/tool transform')
    expected_limits = [(-2.9671, 2.9671), (-1.8326, 1.8326), (-2.9671, 2.9671),
                       (-3.1416, 0), (-2.9671, 2.9671), (-0.0873, 3.8223),
                       (-2.9671, 2.9671), (0, 0.04), (0, 0.04)]
    for i, limits, force, speed in zip(arm + fingers, expected_limits,
                                      TORQUES + (10, 10), (0.5,) * 7 + (0.05, 0.05)):
        if tuple(infos[i][8:10]) != limits or infos[i][10] < force or infos[i][11] < speed:
            raise RuntimeError(f'Incompatible source limits: {infos[i][1]}')
    robot = Panda(client, body, arm, fingers, tool, infos, links)
    for i, q in zip(arm + fingers, HOME + (0.0375, 0.0375)):
        p.resetJointState(body, i, q, physicsClientId=client)
    hand = p.getLinkState(body, links['panda_hand'], computeForwardKinematics=True, physicsClientId=client)
    tcp = p.getLinkState(body, tool, computeForwardKinematics=True, physicsClientId=client)
    relative = p.multiplyTransforms(*p.invertTransform(hand[4], hand[5]), tcp[4], tcp[5])
    if math.dist(relative[0], (0, 0, 0.105)) > 1e-6 or abs(relative[1][3]) < 1 - 1e-6:
        raise RuntimeError('Incompatible Panda tool frame')
    # Internal parallel-jaw coupling; the ball is never constrained to the robot.
    coupling = p.createConstraint(body, fingers[0], body, fingers[1], p.JOINT_GEAR,
                                  (1, 0, 0), (0, 0, 0), (0, 0, 0), physicsClientId=client)
    p.changeConstraint(coupling, gearRatio=-1, erp=0.1, maxForce=10,
                       physicsClientId=client)
    command_arm(robot, HOME)
    command_fingers(robot, 0.0375)
    return robot


def command_arm(robot: Panda, targets) -> None:
    """Apply bounded position motors; targets are seven joint angles in radians."""
    if len(targets) != 7 or any(not math.isfinite(q) or not robot.infos[i][8] <= q <= robot.infos[i][9]
                                for i, q in zip(robot.arm, targets)):
        raise ValueError('Arm target must be seven finite angles within source limits')
    for i, q, force in zip(robot.arm, targets, TORQUES):
        p.setJointMotorControl2(robot.body, i, p.POSITION_CONTROL, targetPosition=q,
                               force=force, maxVelocity=0.5, positionGain=0.1,
                               velocityGain=1, physicsClientId=robot.client)


def command_fingers(robot: Panda, target: float) -> None:
    """Command both independent fingers equally; no mimic parsing is assumed."""
    if not math.isfinite(target) or not 0 <= target <= 0.04:
        raise ValueError('Finger target outside [0, 0.04] m')
    for i in robot.fingers:
        p.setJointMotorControl2(robot.body, i, p.POSITION_CONTROL, targetPosition=target,
                               force=10, maxVelocity=0.05, positionGain=0.1,
                               velocityGain=1, physicsClientId=robot.client)


def pose_errors(robot: Panda, target) -> tuple[float, float]:
    state = p.getLinkState(robot.body, robot.tool, computeForwardKinematics=True,
                           physicsClientId=robot.client)
    return math.dist(target, state[4]), 2 * math.acos(min(1, abs(state[5][0])))


def solve_waypoint(robot: Panda, target) -> tuple[float, ...]:
    """One IK call; validate FK in a separate client, never reset live joints."""
    bounds = ((0.2, 0.6), (-0.3, 0.3), (0.015, 0.4))
    if len(target) != 3 or any(not math.isfinite(v) or not low <= v <= high
                               for v, (low, high) in zip(target, bounds)):
        raise ValueError(f'Waypoint outside reviewed workspace: {target}')
    solution = p.calculateInverseKinematics(robot.body, robot.tool, target, (1, 0, 0, 0),
                                            maxNumIterations=200, residualThreshold=0.0001,
                                            physicsClientId=robot.client)[:7]
    client = p.connect(p.DIRECT)
    try:
        shadow = load_panda(client)
        command_arm(shadow, solution)
        for i, q in zip(shadow.arm, solution):
            p.resetJointState(shadow.body, i, q, physicsClientId=client)
        errors = pose_errors(shadow, target)
        if errors[0] > 0.002 or errors[1] > 0.035:
            raise RuntimeError(f'IK rejected before motion: position/orientation errors={errors}')
    finally:
        p.disconnect(client)
    return tuple(solution)
