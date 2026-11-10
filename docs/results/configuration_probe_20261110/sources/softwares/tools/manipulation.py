"""Trusted fixed-scene composition; no retries or task-success scoring."""

from collections.abc import Callable
import pybullet as p

from hardwares.panda import Panda
from softwares.primitives.motion import move_waypoint
from softwares.primitives.gripper import close_on_ball, contacting_fingers, move_fingers


def grasp_and_transfer(robot: Panda, ball: int, initial_center: tuple,
                       step: Callable[[str], None], event: Callable[[str, dict], None]) -> None:
    """Move one ball with physical contacts; initial center is world meters."""
    def move(name, target):
        result = move_waypoint(robot, target, lambda _: step(name))
        event(name, result)

    move('approach', (0.4, -0.15, 0.2))
    move('descend', initial_center)
    event('grasp', close_on_ball(robot, ball, step))
    for height in (0.04, 0.06, 0.10, 0.15, 0.20, 0.25):
        move('lift', (0.4, -0.15, height))
    if contacting_fingers(robot, ball) != set(robot.fingers):
        raise RuntimeError('Grasp lost: two-pad contact absent at lift completion')
    center = p.getBasePositionAndOrientation(ball, physicsClientId=robot.client)[0]
    if center[2] < initial_center[2] + 0.08:
        raise RuntimeError('Grasp failed: ball did not rise 0.08 m')

    def carrying_step(phase):
        step(phase)
        center = p.getBasePositionAndOrientation(ball, physicsClientId=robot.client)[0]
        if center[2] < initial_center[2] + 0.08 or contacting_fingers(robot, ball) != set(robot.fingers):
            raise RuntimeError('Grasp lost during transport')

    for y in (-0.12, -0.09, -0.06, -0.03, 0.0, 0.03, 0.06, 0.09, 0.12, 0.15):
        result = move_waypoint(robot, (0.4, y, 0.25), lambda _: carrying_step('transfer'))
        event('transfer', result)
    move('release', (0.4, 0.15, 0.16))
    event('open', move_fingers(robot, 0.0375, lambda _: step('release')))
    move('retract', (0.4, 0.15, 0.30))
