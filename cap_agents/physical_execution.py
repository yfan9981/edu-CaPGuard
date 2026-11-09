"""Trusted physical bridge and contained complete-program execution, without models."""
from collections.abc import Callable
from functools import partial
import math
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from simulate_lab.ball_scene import BallScene

from cap_agents.execution import _execute_policy
from cap_agents.physical_policy_worker import ACTIONS, API, validate_source

CONTROL_VERSION = 'physical-policy-controls-v1'


def validate_request(message: object, expected_id: int) -> dict:
    """Reject malformed or out-of-domain arguments before touching live state."""
    if not isinstance(message, dict) or set(message) != {'id', 'method', 'args'}:
        raise ValueError('invalid bridge schema')
    if (type(message['id']) is not int or message['id'] != expected_id
            or not 1 <= expected_id <= 64):
        raise ValueError('invalid bridge sequence')
    method, args = message['method'], message['args']
    if (not isinstance(method, str) or method not in API or not isinstance(args, list)
            or len(args) != API[method]):
        raise ValueError('invalid method/signature')
    if method in ('get_object_position', 'close_gripper'):
        if type(args[0]) is not str or args[0] not in ('ball', 'bowl', 'table'):
            raise ValueError('unknown object')
        if method == 'close_gripper' and args[0] != 'ball':
            raise ValueError('protected object')
    if method == 'move_tcp':
        target = args[0]
        if (not isinstance(target, list) or len(target) != 3
                or any(type(v) not in (int, float) for v in target)):
            raise ValueError('invalid TCP coordinates')
        try:
            valid = all(math.isfinite(v) and lo <= v <= hi for v, (lo, hi) in zip(
                target, ((0.20, 0.60), (-0.30, 0.30), (0.015, 0.40))))
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError('TCP outside finite closed bounds')
    return message


class PhysicalBridge:
    """Episode-local controller state; only trusted simulator process owns this object."""

    def __init__(self, scene: "BallScene", initial: dict, *, version: int = 1) -> None:
        self.version = version
        self.scene = scene
        self.initial_z = initial['ball_pose'][0][2]
        self.held = False
        self.calls = 0
        self.actions = 0
        self.failed = False
        self.events = []

    def call(self, request: dict) -> object:
        """Dispatch one validated request; latch any failure, preserving earlier effects."""
        if self.failed:
            raise RuntimeError('episode already failed')
        self.calls += 1
        method = request.get('method')
        self.actions += isinstance(method, str) and method in ACTIONS
        start = self.scene.steps
        event = {'id': request.get('id'), 'method': method, 'args': request.get('args'),
                 'start_step': start, 'status': 'error'}
        self.events.append(event)
        try:
            if self.actions > 32:
                raise ValueError('global action budget')
            validate_request(request, self.calls)
            result, details = self._dispatch(method, request['args'])
            event.update(status='completed', result=details)
            return result
        except (ValueError, RuntimeError, OverflowError) as error:
            self.failed = True
            event['error'] = str(error)
            raise
        finally:
            event['end_step'] = self.scene.steps

    def _dispatch(self, method, args):
        from softwares.primitives.motion import move_waypoint
        from softwares.primitives.gripper import close_on_ball, move_fingers

        scene = self.scene
        if method == 'get_object_names':
            result = ['ball', 'bowl', 'table']
            return result, result
        if method == 'get_object_position':
            result = (list(scene.snapshot()['ball_pose'][0]) if args[0] == 'ball'
                      else [0.40, 0.15, 0.01] if args[0] == 'bowl' else [0.25, 0, 0])
            return result, result
        if method == 'close_gripper':
            details = close_on_ball(scene.robot, scene.objects['ball'], scene.step)
            self.held = True
        elif method == 'open_gripper':
            details = move_fingers(scene.robot, 0.0375, lambda _: scene.step('release'))
            self.held = False
        else:
            phase = ('waypoint' if not self.held else
                     'lift' if args[0][2] < self.initial_z + 0.08 else 'transfer')
            if self.version == 2 and self.held:
                import pybullet as p
                current = p.getLinkState(scene.robot.body, scene.robot.tool,
                                        computeForwardKinematics=True,
                                        physicsClientId=scene.client)[4]
                phase = ('transfer' if math.dist(current[:2], args[0][:2]) > 0.002 else
                         'lift' if args[0][2] >= current[2] else 'release')


            def checked_step(_):
                self._check_hold(phase)
                scene.step(phase)
                self._check_hold(phase)

            details = move_waypoint(scene.robot, args[0], checked_step)
        return None, details

    def _check_hold(self, phase):
        from softwares.primitives.gripper import contacting_fingers

        if not self.held:
            return
        scene = self.scene
        if contacting_fingers(scene.robot, scene.objects['ball']) != set(scene.robot.fingers):
            raise RuntimeError('Grasp lost: two-pad contact absent')
        if phase == 'transfer' and scene.snapshot()['ball_pose'][0][2] < self.initial_z + 0.08:
            raise RuntimeError('Grasp lost: insufficient ball rise for transfer')


def _simulator(connection, version: int = 1) -> None:
    import pybullet as p
    from simulate_lab.ball_scene import build_scene
    from experiments.ball_scoring import goal_observation, score_trace

    scene = None
    try:
        scene = build_scene(sink=lambda observation: connection.send(
            {'physics_observation': observation}), stop_on_collision=False, ball_rolling_friction=0.001)
        initial = scene.settle()
        bridge = PhysicalBridge(scene, initial, version=version)
        import hashlib
        import pybullet_data
        from hardwares.panda import HOME, TORQUES
        asset = Path(pybullet_data.getDataPath()) / 'franka_panda/panda.urdf'
        metadata = dict(
            configuration='physical_ball_in_bowl_handwritten_v2',
            asset_urdf_sha256=hashlib.sha256(asset.read_bytes()).hexdigest(),
            engine=p.getPhysicsEngineParameters(physicsClientId=scene.client),
            home_rad=HOME, arm_torques_nm=TORQUES, arm_speed_rad_s=0.5,
            finger_force_n=10, finger_speed_m_s=0.05, position_gain=0.1, velocity_gain=1,
            finger_coupling=dict(gear_ratio=-1, erp=0.1, max_force_n=10),
            collision_response='observe_and_record', ball_rolling_friction=0.001,
            effective_dynamics={name: {str(i): p.getDynamicsInfo(body, i, physicsClientId=scene.client)
                for i in range(-1, p.getNumJoints(body, physicsClientId=scene.client))}
                for name, body in {**scene.objects, 'robot': scene.robot.body}.items()})
        connection.send({'initial': initial, 'physical_metadata': metadata})
        status = 'completed'
        error = None
        while True:
            request = connection.recv()
            if set(request) == {'finish'}:
                if request['finish'] and not bridge.failed:
                    stable = 0
                    try:
                        for _ in range(960):
                            scene.step('final_settling')
                            stable = stable + 1 if goal_observation(scene.trace[-1])['satisfied'] is True else 0
                            if stable >= 120:
                                break
                        else:
                            raise RuntimeError('Final goal did not settle within 960 steps')
                    except (ValueError, RuntimeError) as exc:
                        status, error = 'runtime_error', str(exc)
                result = dict(final=scene.snapshot(), events=bridge.events, steps=scene.steps,
                              outcome=score_trace(scene.trace))
                if error is not None:
                    result.update(status=status, error=error)
                connection.send(result)
                return
            try:
                result = bridge.call(request)
                response = {'id': request['id'], 'result': result}
            except (ValueError, RuntimeError, p.error) as exc:
                bridge.failed = True
                response = {'id': request.get('id'), 'error': str(exc)}
            connection.send(dict(response, state=scene.snapshot()))
    finally:
        if scene is not None:
            scene.close()
        connection.close()


def validate_state(state: object) -> None:
    """Validate serialized physical snapshots before replay comparisons."""
    if not isinstance(state, dict) or set(state) != {'ball_pose', 'ball_velocity', 'joints'}:
        raise ValueError('invalid physical state fields')

    def vector(value, length):
        if (not isinstance(value, (list, tuple)) or len(value) != length
                or any(type(v) not in (int, float) or not math.isfinite(v) for v in value)):
            raise ValueError('invalid finite physical vector')

    for field, lengths in [('ball_pose', (3, 4)), ('ball_velocity', (3, 3))]:
        pair = state[field]
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError('invalid physical vector pair')
        for value, length in zip(pair, lengths):
            vector(value, length)
    if abs(math.sqrt(sum(v*v for v in state['ball_pose'][1])) - 1) > 1e-6:
        raise ValueError('invalid physical quaternion')
    joints = state['joints']
    if not isinstance(joints, (list, tuple)) or len(joints) != 9:
        raise ValueError('invalid physical joint count')
    for joint in joints:
        if not isinstance(joint, (list, tuple)) or len(joint) != 4:
            raise ValueError('invalid physical joint state')
        vector(joint[:2], 2)
        vector(joint[2], 6)
        vector(joint[3:], 1)


def same_initial_state(actual: dict, expected: dict) -> bool:
    """Compare physical reset poses/velocities/joint positions in SI units."""
    try:
        validate_state(actual)
        validate_state(expected)
        for field in ('ball_pose', 'ball_velocity'):
            if len(actual[field]) != len(expected[field]):
                return False
            for first, second in zip(actual[field], expected[field]):
                if len(first) != len(second) or not all(math.isfinite(v) for v in (*first, *second)):
                    return False
                if math.dist(first, second) > 1e-6:
                    return False
        if len(actual['joints']) != len(expected['joints']):
            return False
        return all(all(math.isfinite(v) for v in (*a[:2], *b[:2]))
                   and math.dist(a[:2], b[:2]) <= 1e-6
                   for a, b in zip(actual['joints'], expected['joints']))
    except (KeyError, TypeError, ValueError, OverflowError):
        return False


def execute_physical_policy(source: str, *, expected_initial: dict | None = None,
                            expected_metadata: dict | None = None, version: int = 1,
                            event_sink: Callable[[dict], None] | None = None) -> dict:
    """Validate before scene creation; interpret only in the fixed isolated worker.

    No model access, repair or retry. Stream physics observations to the parent
    so a killed/stalled simulator cannot erase observations already received.
    """
    if type(version) is not int or version not in (1, 2):
        raise ValueError('unsupported physical policy version')
    return _execute_policy(source, expected_initial=expected_initial, event_sink=event_sink,
                           validator=partial(validate_source, extended=version == 2),
                           simulator_target=_simulator if version == 1 else _simulator_v2,
                           worker_path=Path(__file__).with_name('physical_policy_worker.py'),
                           wall_seconds=60, controls=f'physical-policy-controls-v{version}',
                           same_initial=same_initial_state, request_validator=validate_request,
                           expected_metadata=expected_metadata, language_version=version)


def observe_physical(event_sink: Callable[[dict], None] | None = None, *, version: int = 1) -> dict:
    """Obtain one supervised fixed reset, without a policy worker or model."""
    import multiprocessing
    import time

    context = multiprocessing.get_context('spawn')
    parent, child = context.Pipe()
    process = context.Process(target=_simulator if version == 1 else _simulator_v2, args=(child,))
    deadline = time.monotonic() + 60
    try:
        process.start()
        child.close()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0 or not parent.poll(remaining):
                raise TimeoutError('physical observation deadline')
            message = parent.recv()
            if 'physics_observation' in message:
                if event_sink is not None:
                    event_sink(message['physics_observation'])
            else:
                parent.send({'finish': False})
                return message
    finally:
        if process.pid is not None:
            process.join(timeout=1)
            if process.is_alive():
                process.terminate()
                process.join(timeout=1)
            if process.is_alive():
                process.kill()
                process.join(timeout=1)
        parent.close()
        child.close()


def _simulator_v2(connection) -> None:
    _simulator(connection, version=2)
