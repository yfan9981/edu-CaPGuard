"""Fixed physical scene and per-step observations for the trusted M7 demo."""

import math
import time
from dataclasses import dataclass, field

import pybullet as p

from hardwares.panda import load_panda, Panda


@dataclass
class BallScene:
    client: int
    robot: Panda
    objects: dict[str, int]
    deadline: float
    steps: int = 0
    trace: list = field(default_factory=list)
    sink: object = None
    stop_on_collision: bool = True

    def snapshot(self) -> dict:
        """Actual world poses, velocities and joints, in SI units."""
        return {
            'ball_pose': p.getBasePositionAndOrientation(self.objects['ball'], physicsClientId=self.client),
            'ball_velocity': p.getBaseVelocity(self.objects['ball'], physicsClientId=self.client),
            'joints': p.getJointStates(self.robot.body, self.robot.arm + self.robot.fingers,
                                       physicsClientId=self.client),
        }

    def step(self, phase: str) -> None:
        if self.steps >= 12000 or time.monotonic() >= self.deadline:
            raise RuntimeError('Physical run step/wall budget exceeded')
        p.stepSimulation(physicsClientId=self.client)
        self.steps += 1
        state = self.snapshot()
        if not all(math.isfinite(v) for field in ('ball_pose', 'ball_velocity')
                   for values in state[field] for v in values):
            raise RuntimeError('Non-finite ball state')
        near = []
        robot = self.robot
        exclusions = {frozenset((robot.links[f'panda_link{i}'], robot.links[f'panda_link{i+1}']))
                      for i in range(7)}
        exclusions.update(frozenset((robot.links[a], robot.links[b])) for a, b in (
            ('panda_link7', 'panda_hand'), ('panda_hand', 'panda_leftfinger'),
            ('panda_hand', 'panda_rightfinger')))
        for name, body in self.objects.items():
            for c in p.getClosestPoints(robot.body, body, 0.002, physicsClientId=self.client):
                if name == 'table' and c[3] == -1:
                    continue
                near.append({'pair': ['robot', name], 'links': [c[3], c[4]], 'distance_m': c[8],
                             'forbidden': (c[8] < -0.001 if name == 'ball'
                                           and c[3] in robot.fingers
                                           and phase in ('grasp', 'lift', 'transfer', 'release')
                                           else c[8] <= 0)})
        for c in p.getClosestPoints(robot.body, robot.body, 0.002, physicsClientId=self.client):
            if c[3] >= c[4] or frozenset((c[3], c[4])) in exclusions:
                continue
            near.append({'pair': ['robot', 'robot'], 'links': [c[3], c[4]], 'distance_m': c[8],
                         'forbidden': c[8] <= 0})
        for name in ('table', 'bowl'):
            for c in p.getClosestPoints(self.objects['ball'], self.objects[name], 0.002,
                                         physicsClientId=self.client):
                near.append({'pair': ['ball', name], 'links': [c[3], c[4]], 'distance_m': c[8],
                             'forbidden': c[8] < -0.001})
        record = {'step': self.steps, 'phase': phase, **state, 'near_pairs': near,
                  'contacts': p.getContactPoints(physicsClientId=self.client),
                  'robot_ball_separation_m': min(
                      (c[8] for c in p.getClosestPoints(robot.body, self.objects['ball'],
                                                        2.0, physicsClientId=self.client)),
                      default=None)}
        self.trace.append(record)
        if self.sink:
            self.sink(record)
        for i, state in zip(robot.arm + robot.fingers, state['joints']):
            if not all(math.isfinite(v) for v in state[:2]) or not robot.infos[i][8] <= state[0] <= robot.infos[i][9]:
                raise RuntimeError(f'Observed joint outside source limits: {i}, {state[:2]}')
        if self.stop_on_collision and any(c['forbidden'] for c in near):
            raise RuntimeError(f'Forbidden collision/penetration at step {self.steps}: {near}')

    def settle(self) -> dict:
        stable = 0
        for _ in range(480):
            self.step('reset_settling')
            velocity = self.snapshot()['ball_velocity']
            stable = stable + 1 if math.dist(velocity[0], (0, 0, 0)) <= 0.005 and math.dist(velocity[1], (0, 0, 0)) <= 0.05 else 0
            if stable >= 120:
                return self.snapshot()
        raise RuntimeError('Reset failed to settle within 480 steps')

    def close(self) -> None:
        if p.isConnected(self.client):
            p.disconnect(self.client)


def build_scene(gui: bool = False, sink=None, stop_on_collision: bool = True,
                ball_rolling_friction: float = 0.0) -> BallScene:
    """Create a fresh world; disconnect on any initialization failure."""
    if not math.isfinite(ball_rolling_friction) or ball_rolling_friction < 0:
        raise ValueError('Ball rolling friction must be finite and nonnegative')
    deadline = time.monotonic() + 60
    client = p.connect(p.GUI if gui else p.DIRECT)
    if client < 0:
        raise RuntimeError('Could not connect to PyBullet')
    try:
        return _build(client, deadline, sink, stop_on_collision, ball_rolling_friction)
    except BaseException:
        p.disconnect(client)
        raise


def _build(client, deadline, sink, stop_on_collision, ball_rolling_friction):
    p.setGravity(0, 0, -9.81, physicsClientId=client)
    p.setTimeStep(1 / 240, physicsClientId=client)
    p.setRealTimeSimulation(0, physicsClientId=client)
    p.setPhysicsEngineParameter(numSolverIterations=100, numSubSteps=0,
                               deterministicOverlappingPairs=1, physicsClientId=client)
    robot = load_panda(client)
    table_shape = p.createCollisionShape(p.GEOM_BOX, halfExtents=(0.6, 0.5, 0.025), physicsClientId=client)
    table = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=table_shape, baseVisualShapeIndex=p.createVisualShape(p.GEOM_BOX, halfExtents=(0.6, 0.5, 0.025), rgbaColor=(0.6,0.6,0.6,1), physicsClientId=client),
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
    ball = p.createMultiBody(baseMass=0.03, baseCollisionShapeIndex=sphere, baseVisualShapeIndex=p.createVisualShape(p.GEOM_SPHERE, radius=0.02, rgbaColor=(0.2,0.4,1,1), physicsClientId=client),
                             basePosition=(0.4, -0.15, 0.021), physicsClientId=client)
    for body in (table, bowl, ball, robot.body):
        indices = range(-1, p.getNumJoints(body, physicsClientId=client))
        for link in indices:
            p.changeDynamics(body, link, lateralFriction=1.0 if body == robot.body and link in robot.fingers else 0.5,
                             rollingFriction=ball_rolling_friction if body == ball else 0,
                             spinningFriction=0, restitution=0, physicsClientId=client)
    return BallScene(client, robot, {'table': table, 'bowl': bowl, 'ball': ball}, deadline, sink=sink,
                     stop_on_collision=stop_on_collision)
