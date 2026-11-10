"""Bounded tool-pose actions; coordinates are world-frame meters."""

from collections.abc import Callable, Sequence

import pybullet as p

from hardwares.panda import Panda, command_arm, pose_errors, solve_waypoint

def move_waypoint(robot: Panda, target: Sequence[float], step: Callable[[str], None]) -> dict:
    """Move by motors, at most 960 steps; step performs scene observations."""
    solution = solve_waypoint(robot, target)
    command_arm(robot, solution)
    stable = 0
    for count in range(1, 961):
        step('waypoint')
        states = p.getJointStates(robot.body, robot.arm, physicsClientId=robot.client)
        errors = pose_errors(robot, target)
        good = (errors[0] <= 0.002 and errors[1] <= 0.035
                and all(abs(s[0] - q) <= 0.01 and abs(s[1]) <= 0.02
                        for s, q in zip(states, solution)))
        stable = stable + 1 if good else 0
        if stable >= 24:
            return {'steps': count, 'target_m': target, 'errors': errors, 'joint_targets': solution}
    raise RuntimeError(f'Waypoint did not converge in 960 steps: errors={errors}')

