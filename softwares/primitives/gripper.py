"""Bounded gripper aperture actions; targets are per-finger meters."""

from collections.abc import Callable

import pybullet as p

from hardwares.panda import Panda, command_fingers

def move_fingers(robot: Panda, target: float, step: Callable[[str], None]) -> dict:
    """Empty-space aperture check only; this is not contact-based grasp closure."""
    command_fingers(robot, target)
    stable = 0
    for count in range(1, 481):
        step('aperture_check')
        positions = [s[0] for s in p.getJointStates(robot.body, robot.fingers, physicsClientId=robot.client)]
        stable = stable + 1 if all(abs(q - target) <= 0.002 for q in positions) else 0
        if stable >= 24:
            return {'steps': count, 'target_per_finger_m': target, 'positions_m': positions}
    raise RuntimeError(f'Aperture check failed in 480 steps: positions={positions}')


def contacting_fingers(robot: Panda, ball: int) -> set[int]:
    """Return pad link IDs with actual ball contact, independent of aperture."""
    return {c[3] for c in p.getContactPoints(robot.body, ball, physicsClientId=robot.client)
            if c[3] in robot.fingers and c[8] <= 0}


def close_on_ball(robot: Panda, ball: int, step: Callable[[str], None]) -> dict:
    """Close once, stopping on two-pad contact within 480 physics steps."""
    command_fingers(robot, 0.0)
    for count in range(1, 481):
        step('grasp')
        if contacting_fingers(robot, ball) == set(robot.fingers):
            return {'steps': count, 'contact_fingers': sorted(robot.fingers)}
    raise RuntimeError('Grasp failed: no two-pad contact in 480 steps')
