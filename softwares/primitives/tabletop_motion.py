"""Versioned tabletop motion; the default v4 numerical behavior is retained.

V4 uses <=50 mm held-transfer subgoals. V5/v6 retain the 2/5 mm development
comparisons; v7 uses <=3 mm and v8/v9 <=10 mm for all held movement.
V9 permits 5 mm positional error; earlier profiles retain 2 mm. All use IK1000, existing
torques/gains/speed and shared budgets. Body/joint resets occur only in shadows.
V10 adds bounded shadow-column planning and quintic timing for carried bottles.
"""
from collections.abc import Callable, Sequence
import math
import pybullet as p
from hardwares.panda import Panda, load_panda, command_arm, pose_errors


def held_subgoal_m(motion_profile: str) -> float:
    """Maximum Cartesian subgoal distance in metres for a versioned held move."""
    increments = {'tabletop-v4': .05, 'tabletop-v5': .002, 'tabletop-v6': .005,
                  'tabletop-v7': .003, 'tabletop-v8': .010, 'tabletop-v9': .010, 'tabletop-v10': .010}
    if motion_profile not in increments:
        raise ValueError('Unsupported tabletop motion profile')
    return increments[motion_profile]


def position_tolerance_m(motion_profile: str) -> float:
    """Versioned Cartesian arrival/IK tolerance; separate from task/safety bounds."""
    held_subgoal_m(motion_profile)  # Validate the same supported controller set.
    return .005 if motion_profile in ('tabletop-v9','tabletop-v10') else .002


def _solve_tabletop(robot: Panda, target, *, tcp_bounds_m=None,
                    position_tolerance: float = .002) -> tuple[float, ...]:
    """One IK call; validate FK in a separate client, never reset live joints."""
    bounds = tcp_bounds_m if tcp_bounds_m is not None else ((0.2, 0.6), (-0.3, 0.3), (0.015, 0.4))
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
        if errors[0] > position_tolerance or errors[1] > 0.035:
            raise RuntimeError(f'IK rejected before motion: position/orientation errors={errors}')
    finally:
        p.disconnect(client)
    return tuple(solution)


def move_tabletop(robot: Panda, target: Sequence[float], step: Callable[[str], None],
                  *, cartesian_transfer: bool = False, tcp_bounds_m=None,
                  motion_profile: str = 'tabletop-v4', held_object: bool = False,
                  planning_scene=None, held_name: str | None = None) -> dict:
    """tabletop-v4: IK1000; <=50 mm subgoals only for held horizontal transport.

    Empty approach and vertical motions retain direct motor waypoints. All
    subgoals share ONE 960-step budget; only the final goal needs 24 quiet samples.
    Arm forces use URDF ratings; gains, speed, safety margins and gripper are unchanged.
    Explicit v5/v6/v7/v8/v9 profiles interpolate held motion at 2/5/3/10/10 mm.
    """
    if motion_profile == 'tabletop-v10':
        from softwares.primitives.smooth_motion import move_smooth
        bottle = held_object and (planning_scene is None or any(
            obj['id']==held_name and 'bottle' in obj['asset'] for obj in planning_scene.specification['objects']))
        return move_smooth(robot,target,step,tcp_bounds_m=tcp_bounds_m,scene=planning_scene,
                           held_name=held_name,smooth=bottle)
    if motion_profile not in ('tabletop-v4', 'tabletop-v5', 'tabletop-v6', 'tabletop-v7', 'tabletop-v8', 'tabletop-v9'):
        raise ValueError('Unsupported tabletop motion profile')
    options = {'tcp_bounds_m': tcp_bounds_m} if tcp_bounds_m is not None else {}
    tolerance = position_tolerance_m(motion_profile)
    if motion_profile == 'tabletop-v9':
        options['position_tolerance'] = tolerance
    endpoint_solution = _solve_tabletop(robot, target, **options)
    start = p.getLinkState(robot.body,robot.tool,computeForwardKinematics=True,
                           physicsClientId=robot.client)[4]
    # V5 addresses the observed held-object lateral arcs during vertical motion.
    # Motors, gains, speed/force limits and the shared step budget are unchanged.
    held_cartesian = motion_profile != 'tabletop-v4' and held_object
    increment = held_subgoal_m(motion_profile) if held_cartesian else .05
    count = max(1,math.ceil(math.dist(start,target)/increment)) if cartesian_transfer or held_cartesian else 1
    goals = [tuple(a+(b-a)*i/count for a,b in zip(start,target)) for i in range(1,count+1)]
    used = 0
    details = []
    for index,goal in enumerate(goals):
        solution = endpoint_solution if count == 1 else _solve_tabletop(robot, goal, **options)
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
            reached = errors[0] <= tolerance and errors[1] <= .035
            quiet = reached and all(abs(s[0]-q)<=.01 and abs(s[1])<=.02 for s,q in zip(states,solution))
            stable = stable+1 if quiet else 0
            if (final and stable>=24) or (not final and reached):
                details.append(dict(target_m=goal,end_step=used,errors=errors))
                break
        else:
            raise RuntimeError(f'Tabletop waypoint did not converge within shared 960 steps: goal={goal}, errors={errors}')
    return dict(steps=used,target_m=target,errors=errors,joint_targets=solution,
                profile=motion_profile,ik_max_iterations=1000,cartesian_increment_m=increment,
                position_tolerance_m=tolerance, cartesian_transfer=cartesian_transfer,subgoals=details)
