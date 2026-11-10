"""Fixed research-informed tabletop-v4 profile; legacy primitives stay byte-identical.

1000 IK iterations and <=50 mm held-transfer subgoals. No physical/body resets in
live episodes. URDF-rated arm torques; unchanged gains, speeds, collision and execution budgets.
"""
from collections.abc import Callable, Sequence
import math
import pybullet as p
from hardwares.panda import Panda, load_panda, command_arm, pose_errors

def _solve_tabletop(robot: Panda, target) -> tuple[float, ...]:
    """One IK call; validate FK in a separate client, never reset live joints."""
    bounds = ((0.2, 0.6), (-0.3, 0.3), (0.015, 0.4))
    if len(target) != 3 or any(not math.isfinite(v) or not low <= v <= high
                               for v, (low, high) in zip(target, bounds)):
        raise ValueError(f'Waypoint outside reviewed workspace: {target}')
    solution = p.calculateInverseKinematics(robot.body, robot.tool, target, (1, 0, 0, 0),
                                            maxNumIterations=1000, residualThreshold=0.0001,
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


def move_tabletop(robot: Panda, target: Sequence[float], step: Callable[[str], None],
                  *, cartesian_transfer: bool = False) -> dict:
    """tabletop-v4: IK1000; <=50 mm subgoals only for held horizontal transport.

    Empty approach and vertical motions retain direct motor waypoints. All
    subgoals share ONE 960-step budget; only the final goal needs 24 quiet samples.
    Arm forces use URDF ratings; gains, speed, safety margins and gripper are unchanged.
    """
    endpoint_solution = _solve_tabletop(robot,target)
    start = p.getLinkState(robot.body,robot.tool,computeForwardKinematics=True,
                           physicsClientId=robot.client)[4]
    count = max(1,math.ceil(math.dist(start,target)/.05)) if cartesian_transfer else 1
    goals = [tuple(a+(b-a)*i/count for a,b in zip(start,target)) for i in range(1,count+1)]
    used = 0
    details = []
    for index,goal in enumerate(goals):
        solution = endpoint_solution if count == 1 else _solve_tabletop(robot,goal)
        command_arm(robot,solution)
        for link,q in zip(robot.arm,solution):
            p.setJointMotorControl2(robot.body,link,p.POSITION_CONTROL,targetPosition=q,
                force=robot.infos[link][10],maxVelocity=.5,positionGain=.1,velocityGain=1,
                physicsClientId=robot.client)
        stable = 0
        final = index == len(goals)-1
        while used < 960:
            step('waypoint')
            used += 1
            states = p.getJointStates(robot.body,robot.arm,physicsClientId=robot.client)
            errors = pose_errors(robot,goal)
            reached = errors[0] <= .002 and errors[1] <= .035
            quiet = reached and all(abs(s[0]-q)<=.01 and abs(s[1])<=.02 for s,q in zip(states,solution))
            stable = stable+1 if quiet else 0
            if (final and stable>=24) or (not final and reached):
                details.append(dict(target_m=goal,end_step=used,errors=errors))
                break
        else:
            raise RuntimeError(f'Tabletop waypoint did not converge within shared 960 steps: goal={goal}, errors={errors}')
    return dict(steps=used,target_m=target,errors=errors,joint_targets=solution,
                profile='tabletop-v4',ik_max_iterations=1000,cartesian_increment_m=.05,
                cartesian_transfer=cartesian_transfer,subgoals=details)
