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
