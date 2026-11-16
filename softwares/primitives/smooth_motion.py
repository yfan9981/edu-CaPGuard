"""Small time-scaled Cartesian controller; fixed budgets and existing Panda motors."""
from collections.abc import Callable, Sequence
import math

import pybullet as p

from hardwares.panda import Panda, command_arm, load_panda, pose_errors
from softwares.primitives.column_path import ColumnPathChecker, MotionPlanningError


def quintic_progress(fraction: float) -> float:
    """Unit progress with zero endpoint velocity/acceleration; fraction in [0,1]."""
    if not math.isfinite(fraction) or not 0 <= fraction <= 1:
        raise ValueError('Trajectory fraction must be finite and within [0,1]')
    return fraction**3 * (10 + fraction * (-15 + 6 * fraction))


def joint_path(robot: Panda, target: Sequence[float], bounds, *, scene=None,
               held_name: str | None = None, via: tuple = ()) -> tuple[list, list, int]:
    """Plan <=10 mm Cartesian samples using one FK/IK shadow, never live resets.

    World positions are metres. This plans geometry, not a physical success or
    continuous-collision certificate. The path includes the observed start joints.
    """
    for point in (*via,target):
        if len(point) != 3 or any(not math.isfinite(v) or not lo <= v <= hi
                                 for v, (lo, hi) in zip(point,bounds)):
            raise ValueError('Waypoint outside finite closed TCP workspace')
    start = p.getLinkState(robot.body, robot.tool, computeForwardKinematics=True,
                           physicsClientId=robot.client)[4]
    states = p.getJointStates(robot.body, robot.arm + robot.fingers, physicsClientId=robot.client)
    current = tuple(state[0] for state in states[:7])
    goals = []
    previous = start
    for destination in (*via,target):
        count = max(1,math.ceil(math.dist(previous,destination)/.010))
        goals.extend([a+(b-a)*index/count for a,b in zip(previous,destination)]
                     for index in range(1,count+1))
        previous = destination
    client = p.connect(p.DIRECT)
    try:
        shadow = load_panda(client)
        for link, state in zip(shadow.arm + shadow.fingers, states):
            p.resetJointState(shadow.body, link, state[0], physicsClientId=client)
        path = [current]
        has_columns = scene is not None and any(region['role']=='forbidden'
                                                for region in scene.specification['regions'])
        checker = ColumnPathChecker(shadow,scene,held_name) if has_columns else None
        if checker is not None:
            checker.check(current)
        for goal in goals:
            solution = tuple(p.calculateInverseKinematics(shadow.body, shadow.tool, goal, (1,0,0,0),
                maxNumIterations=1000, residualThreshold=.0001, physicsClientId=client)[:7])
            # Validate the complete candidate before the first live motor command.
            command_arm(shadow, solution)
            for link, value in zip(shadow.arm, solution):
                p.resetJointState(shadow.body, link, value, physicsClientId=client)
            errors = pose_errors(shadow, goal)
            if errors[0] > .005 or errors[1] > .035:
                raise RuntimeError(f'Smooth path IK did not meet pose tolerance: {errors}')
            if max(abs(a-b) for a,b in zip(path[-1], solution)) > .35:
                raise RuntimeError('Smooth path has a discontinuous IK branch')
            if checker is not None:
                checker.check_segment(path[-1],solution)
            path.append(solution)
        return path, [list(start),*goals], checker.samples if checker is not None else 0
    finally:
        p.disconnect(client)


def move_smooth(robot: Panda, target: Sequence[float], step: Callable[[str], None], *,
                tcp_bounds_m=None, scene=None, held_name: str | None = None,
                smooth: bool = True, **_options) -> dict:
    """Execute one planned motion with quintic time scaling and a 960-step cap.

    Keeps v9's force/gain/speed ceilings, 5 mm/0.035 rad arrival tolerances and
    24 quiet final samples. Cartesian time scaling is not a joint-jerk guarantee.
    Planning, motion and failure are a single primitive attempt with no retry.
    """
    bounds = tcp_bounds_m or ((.2,.65),(-.3,.3),(.015,.4))
    candidates = [()]
    if scene is not None and any(region['role']=='forbidden' for region in scene.specification['regions']):
        start = p.getLinkState(robot.body,robot.tool,computeForwardKinematics=True,
                               physicsClientId=robot.client)[4]
        height = max(start[2],target[2])
        for axis in (1,0):
            for boundary in (bounds[axis][0]+.02,bounds[axis][1]-.02):
                first,second = list(start),list(target)
                first[axis] = second[axis] = boundary
                first[2] = second[2] = height
                candidates.append((first,second))
    rejected = []
    for candidate in candidates:
        try:
            path, positions, samples = joint_path(robot,target,bounds,scene=scene,
                                                  held_name=held_name,via=candidate)
            break
        except MotionPlanningError as exc:
            rejected.append(exc.record)
    else:
        raise MotionPlanningError('controller_no_clear_candidate_path',
                                  dict(candidates=len(candidates),stops=rejected))
    planning = dict(route='direct' if not candidate else 'bounded_detour',
                    candidates_checked=len(rejected)+1,collision_samples=samples)
    if not smooth:
        used = quiet = 0
        for index,(goal,position) in enumerate(zip(path[1:],positions[1:]),1):
            if used >= 960:
                raise RuntimeError('Checked waypoint did not converge within shared 960 steps')
            quiet = 0
            command_arm(robot,goal)
            for link,value in zip(robot.arm,goal):
                p.setJointMotorControl2(robot.body,link,p.POSITION_CONTROL,targetPosition=value,
                    force=robot.infos[link][10],maxVelocity=.5,positionGain=.1,velocityGain=1,
                    physicsClientId=robot.client)
            while used < 960:
                step('waypoint');used += 1
                errors = pose_errors(robot,position)
                reached = errors[0] <= .005 and errors[1] <= .035
                states = p.getJointStates(robot.body,robot.arm,physicsClientId=robot.client)
                settled = reached and all(abs(state[0]-q)<=.01 and abs(state[1])<=.02
                                          for state,q in zip(states,goal))
                quiet = quiet+1 if settled else 0
                if (index==len(path)-1 and quiet>=24) or (index<len(path)-1 and reached):
                    break
            else:
                raise RuntimeError('Checked waypoint did not converge within shared 960 steps')
        return dict(profile='tabletop-v10',steps=used,target_m=list(target),errors=errors,
                    planning=planning,timing='bounded-waypoints',path_samples=len(path),
                    cartesian_increment_m=.010,position_tolerance_m=.005,joint_targets=path[-1])
    timestep = p.getPhysicsEngineParameters(physicsClientId=robot.client)['fixedTimeStep']
    start = p.getLinkState(robot.body, robot.tool, computeForwardKinematics=True,
                           physicsClientId=robot.client)[4]
    distance = sum(math.dist(a,b) for a,b in zip(positions,positions[1:]))
    # The quintic's max first/second derivatives are 1.875 and approximately 5.774.
    slope = max(abs(b-a)*(len(path)-1) for before, after in zip(path,path[1:])
                for a,b in zip(before,after))
    duration = max(1., 1.875*distance/.12, math.sqrt(5.774*distance/.25), 1.875*slope/.4)
    ticks = math.ceil(duration/timestep)
    if ticks + 24 > 960:
        raise MotionPlanningError('controller_smooth_path_exceeds_960_steps',planning)
    previous = path[0]
    quiet = 0
    for used in range(1, 961):
        progress = quintic_progress(min(1., used/ticks)) * (len(path)-1)
        index = min(len(path)-2, int(progress))
        fraction = progress-index
        goal = tuple(a+(b-a)*fraction for a,b in zip(path[index],path[index+1]))
        command_arm(robot, goal)
        for link, value, old in zip(robot.arm, goal, previous):
            p.setJointMotorControl2(robot.body, link, p.POSITION_CONTROL, targetPosition=value,
                targetVelocity=(value-old)/timestep, force=robot.infos[link][10],
                maxVelocity=.5, positionGain=.1, velocityGain=1, physicsClientId=robot.client)
        previous = goal
        step('waypoint')
        errors = pose_errors(robot, target)
        states = p.getJointStates(robot.body, robot.arm, physicsClientId=robot.client)
        settled = (used >= ticks and errors[0] <= .005 and errors[1] <= .035
                   and all(abs(state[0]-q) <= .01 and abs(state[1]) <= .02
                           for state,q in zip(states,path[-1])))
        quiet = quiet+1 if settled else 0
        if quiet >= 24:
            return dict(profile='tabletop-v10', steps=used, target_m=list(target),
                errors=errors, joint_targets=path[-1], trajectory_ticks=ticks,
                cartesian_increment_m=.010, position_tolerance_m=.005,
                timing='quintic-progress', path_samples=len(path),planning=planning)
    raise RuntimeError(f'Smooth waypoint did not converge within shared 960 steps: errors={errors}')
