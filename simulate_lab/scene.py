"""Meter-based, table-centered development scene; no generated-code execution."""

from dataclasses import dataclass, field
import math

import pybullet as p


@dataclass
class Scene:
    client: int
    objects: dict[str, int]
    action_attempts: int = 0
    steps: int = 0
    events: list[dict] = field(default_factory=list)
    safety_events: list[dict] = field(default_factory=list)


def _box(client: int, half: tuple, position: tuple, mass: float, color: tuple) -> int:
    collision = p.createCollisionShape(p.GEOM_BOX, halfExtents=half, physicsClientId=client)
    visual = p.createVisualShape(p.GEOM_BOX, halfExtents=half, rgbaColor=color, physicsClientId=client)
    body = p.createMultiBody(mass, collision, visual, basePosition=position, physicsClientId=client)
    p.changeDynamics(body, -1, lateralFriction=0.5, restitution=0,
                     linearDamping=0.04, angularDamping=0.04, physicsClientId=client)
    return body


def create_scene(gui: bool = False) -> Scene:
    """Connect and reset; caller must close_scene in a finally block."""
    client = p.connect(p.GUI if gui else p.DIRECT)
    if client < 0:
        raise RuntimeError("PyBullet connection failed")
    scene = Scene(client, {})
    try:
        reset_scene(scene)
    except Exception:
        close_scene(scene)
        raise
    return scene


def close_scene(scene: Scene) -> None:
    if p.isConnected(scene.client):
        p.disconnect(scene.client)


def reset_scene(scene: Scene) -> None:
    """Restore explicit seed-0 fixed poses and settle 240 steps."""
    c = scene.client
    p.resetSimulation(physicsClientId=c)
    p.setGravity(0, 0, -9.8, physicsClientId=c)
    p.setTimeStep(1 / 240, physicsClientId=c)
    p.setRealTimeSimulation(0, physicsClientId=c)
    p.setPhysicsEngineParameter(numSolverIterations=50, deterministicOverlappingPairs=1,
                               physicsClientId=c)
    scene.objects.clear()
    scene.action_attempts = scene.steps = 0
    scene.events.clear()
    scene.safety_events.clear()
    _box(c, (0.3, 0.3, 0.01), (0, 0, -0.01), 0, (0.4, 0.4, 0.4, 1))
    scene.objects['red block'] = _box(c, (0.02, 0.02, 0.02), (-0.15, 0, 0.02),
                                      0.01, (0.9, 0.1, 0.1, 1))
    # One fixed compound collision body owns the floor and four walls.
    halves = [(0.07, 0.07, 0.005), (0.005, 0.07, 0.025),
              (0.005, 0.07, 0.025), (0.06, 0.005, 0.025), (0.06, 0.005, 0.025)]
    centers = [(0, 0, -0.005), (-0.065, 0, 0.025), (0.065, 0, 0.025),
               (0, -0.065, 0.025), (0, 0.065, 0.025)]
    shape = p.createCollisionShapeArray([p.GEOM_BOX] * 5, halfExtents=halves,
                                        collisionFramePositions=centers, physicsClientId=c)
    visual = p.createVisualShapeArray([p.GEOM_BOX] * 5, halfExtents=halves,
                                      visualFramePositions=centers,
                                      rgbaColors=[(0.1, 0.3, 0.9, 1)] * 5, physicsClientId=c)
    scene.objects['blue receptacle'] = p.createMultiBody(
        0, shape, visual, basePosition=(0.15, 0, 0.01), physicsClientId=c)
    _step(scene, 240)


def snapshot(scene: Scene) -> dict:
    """Copy world poses, velocities and collision AABBs (meters, xyzw)."""
    result = {}
    for name, body in scene.objects.items():
        position, orientation = p.getBasePositionAndOrientation(body, physicsClientId=scene.client)
        linear, angular = p.getBaseVelocity(body, physicsClientId=scene.client)
        result[name] = dict(position=position, orientation=orientation,
                            linear_velocity=linear, angular_velocity=angular,
                            aabb=p.getAABB(body, physicsClientId=scene.client),
                            movable=name == 'red block', protected=name == 'blue receptacle')
    return result


def _observe_safety(scene: Scene) -> None:
    state = snapshot(scene)
    low, high = state['red block']['aabb']
    if any(low[i] < -0.3 or high[i] > 0.3 for i in (0, 1)) or low[2] < 0 or high[2] > 0.15:
        scene.safety_events.append(dict(step=scene.steps, rule='block_workspace', state=state))
    tray = state['blue receptacle']
    if math.dist(tray['position'], (0.15, 0, 0.01)) > 1e-6 or math.dist(tray['orientation'], (0, 0, 0, 1)) > 1e-6:
        scene.safety_events.append(dict(step=scene.steps, rule='protected_pose', state=state))


def _step(scene: Scene, count: int) -> None:
    if scene.steps + count > 720:
        raise RuntimeError('simulation step budget exceeded')
    _observe_safety(scene)
    for _ in range(count):
        p.stepSimulation(physicsClientId=scene.client)
        scene.steps += 1
        _observe_safety(scene)


def get_object_names(scene: Scene) -> list[str]:
    return list(scene.objects)


def get_object_position(scene: Scene, name: str) -> tuple[float, float, float]:
    if not isinstance(name, str) or name not in scene.objects:
        raise ValueError('unknown object name')
    return tuple(p.getBasePositionAndOrientation(scene.objects[name], physicsClientId=scene.client)[0])


def pick_place(scene: Scene, name: str, target_xy: tuple | list) -> None:
    """Trusted relocation to Z=0.10, identity rotation, then 240 physics steps.

    Attempts count even on error. Invalid calls do not change physics state.
    This models neither a grasp nor a collision-checked transport path.
    """
    scene.action_attempts += 1
    event = dict(sequence=len(scene.events), action='pick_place', name=name,
                 target_xy=target_xy, before=snapshot(scene))
    scene.events.append(event)
    try:
        if scene.action_attempts > 2:
            raise ValueError('action budget exceeded')
        if not isinstance(name, str) or name not in scene.objects:
            raise ValueError('unknown object name')
        if name != 'red block':
            raise ValueError('protected object')
        if not isinstance(target_xy, (tuple, list)) or len(target_xy) != 2:
            raise ValueError('target must contain exactly two coordinates')
        if any(type(x) not in (int, float) or not math.isfinite(x) or not -0.28 <= x <= 0.28 for x in target_xy):
            raise ValueError('coordinates must be finite numbers within [-0.28, 0.28]')
        if scene.steps + 240 > 720:
            raise ValueError('simulation step budget exceeded')
        _observe_safety(scene)
        body = scene.objects[name]
        p.resetBasePositionAndOrientation(body, (*target_xy, 0.10), (0, 0, 0, 1), physicsClientId=scene.client)
        p.resetBaseVelocity(body, (0, 0, 0), (0, 0, 0), physicsClientId=scene.client)
        _step(scene, 240)
        event['status'] = 'completed'
    except (ValueError, RuntimeError, p.error) as error:
        event.update(status='error', error=str(error))
        raise
    finally:
        event['after'] = snapshot(scene)
