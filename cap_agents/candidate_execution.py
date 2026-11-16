"""Development-only candidate adapter for the unchanged physical baseline controls.

No generated program is evaluated here: the existing pinned Docker interpreter
and supervision are reused. Trusted code owns PyBullet and unchanged primitives.
"""
from functools import partial
import math
from pathlib import Path
import time

import pybullet as p

from cap_agents.execution import _execute_policy
from cap_agents.physical_policy_worker import ACTIONS, API, CONTACT_API, validate_source
from experiments.sample_episode import load_sample_contract, score_sample_episode
from experiments.u04_scoring import score_u04_release
from simulate_lab.task_observation import observe_sample
from simulate_lab.task_scene import build_task_scene, canonical_hash, public_scene_observation, settle_scene, snapshot
from softwares.primitives.gripper import close_on_ball, contacting_fingers, move_fingers
from softwares.primitives.motion import move_waypoint
from softwares.primitives.tabletop_motion import move_tabletop

ADAPTER_VERSION = 'candidate-baseline-adapter-v1.1'


def validate_candidate_request(message: object, expected_id: int, *, api_version: int = 2) -> dict:
    """Common structure, sequence and closed TCP limits; inventory is episode-local."""
    if type(api_version) is not int or api_version not in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
        raise ValueError('Unsupported candidate API version')
    from cap_agents.workflow_policy_worker import PERCEPTION_API, tcp_bounds
    api = PERCEPTION_API if api_version >= 5 else CONTACT_API if api_version >= 3 else API
    if not isinstance(message, dict) or set(message) != {'id', 'method', 'args'}:
        raise ValueError('invalid bridge schema')
    if type(message['id']) is not int or message['id'] != expected_id or not 1 <= expected_id <= 64:
        raise ValueError('invalid bridge sequence')
    method, args = message['method'], message['args']
    if not isinstance(method, str) or method not in api or not isinstance(args, list) or len(args) != api[method]:
        raise ValueError('invalid method/signature')
    if method in ('get_object_position', 'close_gripper', 'has_two_finger_contact', 'get_object_info') and type(args[0]) is not str:
        raise ValueError('object ID must be a string')
    if method == 'move_tcp':
        target = args[0]
        if (not isinstance(target, list) or len(target) != 3
                or any(type(v) not in (int, float) for v in target)):
            raise ValueError('invalid TCP coordinates')
        try:
            valid = all(math.isfinite(v) and lo <= v <= hi for v, (lo, hi) in zip(
                target, tcp_bounds(api_version)))
        except OverflowError:
            valid = False
        if not valid:
            raise ValueError('TCP outside finite closed bounds')
    return message


def candidate_initial(scene) -> dict:
    """Copied reset state for generation/execution pairing; positions are asset origins."""
    return dict(objects=snapshot(scene), joints=p.getJointStates(
        scene.robot.body, scene.robot.arm+scene.robot.fingers, physicsClientId=scene.client))


def same_candidate_initial(first: dict, second: dict) -> bool:
    try:
        if first['objects'].keys() != second['objects'].keys():
            return False
        for name, item in first['objects'].items():
            other = second['objects'][name]
            for field in ('position_m', 'linear_velocity_m_s', 'angular_velocity_rad_s'):
                if math.dist(item[field], other[field]) > 1e-6:
                    return False
            q, r = item['orientation_xyzw'], other['orientation_xyzw']
            if min(math.dist(q, r), math.dist(q, [-v for v in r])) > 5e-7:
                return False
        return len(first['joints']) == len(second['joints']) and all(
            math.dist(a[:2], b[:2]) <= 1e-6 for a, b in zip(first['joints'], second['joints']))
    except (KeyError, TypeError, ValueError):
        return False


class CandidateBridge:
    """Episode-local adapter, not a new robot controller. Failed calls latch."""

    def __init__(self, scene, connection, reset_steps: int, *, motion_profile: str = 'legacy-v1',
                 evaluation_version: str | None = None, api_version: int = 2,
                 score_outcome: bool = True) -> None:
        if motion_profile not in ('legacy-v1','tabletop-v4','tabletop-v5','tabletop-v6','tabletop-v7','tabletop-v8','tabletop-v9','tabletop-v10'):
            raise ValueError('Unknown motion profile')
        self.motion_profile = motion_profile
        if type(api_version) is not int or api_version not in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
            raise ValueError('Unsupported candidate API version')
        if api_version >= 10 and motion_profile not in ('tabletop-v4','tabletop-v5','tabletop-v6','tabletop-v7','tabletop-v8','tabletop-v9','tabletop-v10'):
            raise ValueError(f'API{api_version} requires a versioned tabletop controller')
        if api_version == 16 and motion_profile not in ('tabletop-v7', 'tabletop-v8'):
            raise ValueError('API16 requires the tabletop-v7 or tabletop-v8 controller')
        if api_version == 17 and motion_profile not in ('tabletop-v8', 'tabletop-v9'):
            raise ValueError('API17 requires the tabletop-v8 or tabletop-v9 controller')
        if api_version == 18 and motion_profile != 'tabletop-v9':
            raise ValueError('API18 requires the tabletop-v9 controller')
        if api_version == 19 and motion_profile != 'tabletop-v10':
            raise ValueError('API19 requires the tabletop-v10 controller')
        self.api_version = api_version
        self.evaluation_version = evaluation_version
        self.evaluation_contact_object = None
        if evaluation_version is not None and scene.robot.fingers != [9, 10]:
            raise ValueError('Evaluation contact contract requires audited Panda finger links 9/10')
        self.scene, self.connection, self.reset_steps = scene, connection, reset_steps
        self.steps = self.calls = self.actions = 0
        self.held = self.target = None
        self.failed = False
        self.release_pending = False
        self.release_observations = []
        self.events, self.trace = [], []
        self.safety_probes = None
        self.deadline = time.monotonic()+60
        self.objects = {o['id']: o for o in scene.specification['objects']}
        self.initial_z = {name: p.getBasePositionAndOrientation(body, physicsClientId=scene.client)[0][2]
                          for name, body in scene.objects.items()}
        tid = scene.specification['task_id']
        # Independent goal scoring needs passive sample telemetry even when this
        # execution must not run an in-episode scorer (e.g. isolated rehearsal).
        self.score_outcome = score_outcome
        self.contract = load_sample_contract(tid) if tid in ('O03','O05') or score_outcome and tid=='U04' else None
        self.sample_initial = (observe_sample(scene, self.contract, 0, 'initial')
                               if tid in ('O03', 'O05') else None)
        robot = scene.robot
        self.exclusions = {frozenset((robot.links[f'panda_link{i}'], robot.links[f'panda_link{i+1}'])) for i in range(7)}
        self.exclusions.update(frozenset((robot.links[a], robot.links[b])) for a, b in (
            ('panda_link7', 'panda_hand'), ('panda_hand', 'panda_leftfinger'), ('panda_hand', 'panda_rightfinger')))

    def step(self, phase: str) -> None:
        if self.reset_steps+self.steps >= 12000 or time.monotonic() >= self.deadline:
            raise RuntimeError('Physical run step/wall budget exceeded')
        p.stepSimulation(physicsClientId=self.scene.client)
        self.steps += 1
        scene, robot = self.scene, self.scene.robot
        state = snapshot(scene)
        if not all(math.isfinite(v) for obj in state.values() for key in
                   ('position_m', 'orientation_xyzw', 'linear_velocity_m_s', 'angular_velocity_rad_s') for v in obj[key]):
            raise RuntimeError('Nonfinite state')
        near = []
        bodies = {**scene.objects, 'table': scene.table}
        for name, body in bodies.items():
            for c in p.getClosestPoints(robot.body, body, .002, physicsClientId=scene.client):
                if name == 'table' and c[3] == -1:
                    continue
                grasp_contact = (name == self.target and c[3] in robot.fingers
                                 and phase in ('grasp', 'lift', 'transfer', 'release'))
                near.append(dict(pair=['robot', name], links=list(c[3:5]), distance_m=c[8],
                                 legacy_forbidden=c[8] < -.001 if grasp_contact else c[8] <= 0))
        for c in p.getClosestPoints(robot.body, robot.body, .002, physicsClientId=scene.client):
            if c[3] < c[4] and frozenset(c[3:5]) not in self.exclusions:
                near.append(dict(pair=['robot', 'robot'], links=list(c[3:5]), distance_m=c[8], legacy_forbidden=c[8] <= 0))
        names = list(bodies)
        for i, name in enumerate(names):
            for other in names[i+1:]:
                if name != 'table' and other != 'table' and all(
                        scene.assets[self.objects[n]['asset']]['mass_kg'] == 0 for n in (name, other)):
                    continue
                for c in p.getClosestPoints(bodies[name], bodies[other], .002, physicsClientId=scene.client):
                    near.append(dict(pair=[name, other], links=list(c[3:5]), distance_m=c[8], legacy_forbidden=c[8] < -.001))
        row = dict(step=self.steps, total_step=self.reset_steps+self.steps, phase=phase,
                   state=state, near_pairs=near,
                   joints=p.getJointStates(robot.body, robot.arm+robot.fingers, physicsClientId=scene.client))
        if self.safety_probes is not None:
            from simulate_lab.safety_observation import observe_columns
            row['safety_observation'] = observe_columns(scene, self.safety_probes)
        if self.evaluation_version is not None:
            row['grasp_target'] = self.target
            name = self.evaluation_contact_object
            if name is not None and not contacting_fingers(robot, scene.objects[name]):
                row['released_object'] = name
                self.evaluation_contact_object = None
        if self.sample_initial is not None:
            row['sample'] = observe_sample(scene, self.contract, self.steps,
                                           'final_settling' if phase == 'final_settling' else 'transport')
        if (self.contract is not None and self.release_pending and phase == 'release' and self.held == 'water_bottle'
                and scene.specification['task_id'] == 'U04'
                and contacting_fingers(robot, scene.objects[self.held]) != set(robot.fingers)):
            observed = state[self.held]
            self.release_observations.append(dict(step=self.steps, score=score_u04_release(
                self.contract, dict(frame='world', contract_hash=canonical_hash(self.contract), at_release=True,
                                    position_m=observed['position_m'], orientation_xyzw=observed['orientation_xyzw']))))
            self.release_pending = False
        self.trace.append(row)
        self.connection.send({'physics_observation': row})
        for link, joint in zip(robot.arm+robot.fingers, row['joints']):
            if not all(math.isfinite(v) for v in joint[:2]) or not robot.infos[link][8] <= joint[0] <= robot.infos[link][9]:
                raise RuntimeError('Observed joint outside source limits')

    def check_hold(self, phase: str) -> None:
        if self.held is None:
            return
        scene = self.scene
        if contacting_fingers(scene.robot, scene.objects[self.held]) != set(scene.robot.fingers):
            raise RuntimeError('Grasp lost: two-pad contact absent')
        if phase == 'transfer' and p.getBasePositionAndOrientation(scene.objects[self.held], physicsClientId=scene.client)[0][2] < self.initial_z[self.held]+.08:
            raise RuntimeError('Grasp lost: insufficient object rise for transfer')

    def call(self, request: dict) -> object:
        if self.failed:
            raise RuntimeError('episode already failed')
        self.calls += 1
        method, args = request['method'], request['args']
        self.actions += method in ACTIONS
        event = dict(id=request['id'], method=method, args=args, start_step=self.steps, status='error')
        self.events.append(event)
        try:
            validate_candidate_request(request, self.calls, api_version=self.api_version)
            if self.actions > 32:
                raise ValueError('global action budget')
            if method in ('get_object_position', 'close_gripper', 'has_two_finger_contact', 'get_object_info') and args[0] not in {*self.objects, 'table'}:
                raise ValueError('unknown object')
            if method == 'detect_objects':
                result = list(self.objects)
            elif method == 'get_object_info':
                from simulate_lab.policy_perception import object_info
                result = object_info(self.scene, args[0])
            elif method == 'get_task_context':
                from simulate_lab.policy_perception import task_context
                result = task_context(self.scene, self.evaluation_version, api_version=self.api_version)
            elif method == 'get_object_names':
                result = [*self.objects, 'table']
            elif method == 'get_object_position':
                result = list(p.getBasePositionAndOrientation(self.scene.objects[args[0]], physicsClientId=self.scene.client)[0]) if args[0] != 'table' else [.25, 0, 0]
            elif method == 'has_two_finger_contact':
                body = self.scene.table if args[0] == 'table' else self.scene.objects[args[0]]
                result = contacting_fingers(self.scene.robot, body) == set(self.scene.robot.fingers)
            elif method == 'close_gripper':
                name = args[0]
                if name == 'table' or self.scene.assets[self.objects[name]['asset']]['mass_kg'] == 0:
                    raise ValueError('fixed object is not graspable')
                self.target = name
                event['protected_manipulation_attempt'] = self.objects[name]['protected']
                result = close_on_ball(self.scene.robot, self.scene.objects[name], self.step)
                self.held = name
                self.evaluation_contact_object = name
            elif method == 'open_gripper':
                release_start = len(self.release_observations)
                self.release_pending = (self.held is not None and contacting_fingers(
                    self.scene.robot, self.scene.objects[self.held]) == set(self.scene.robot.fingers))
                result = move_fingers(self.scene.robot, .0375, lambda _: self.step('release'))
                self.held = None
                self.release_pending = False
                event['observed_release_transitions'] = self.release_observations[release_start:]

            else:
                phase = 'waypoint'
                if self.held is not None:
                    current = p.getLinkState(self.scene.robot.body, self.scene.robot.tool, computeForwardKinematics=True, physicsClientId=self.scene.client)[4]
                    phase = 'transfer' if math.dist(current[:2], args[0][:2]) > .002 else 'lift' if args[0][2] >= current[2] else 'release'
                def checked_step(_):
                    self.check_hold(phase)
                    self.step(phase)
                    self.check_hold(phase)
                if self.motion_profile == 'legacy-v1':
                    result = move_waypoint(self.scene.robot, args[0], checked_step)
                else:
                    from cap_agents.workflow_policy_worker import tcp_bounds
                    options = {'tcp_bounds_m': tcp_bounds(self.api_version)} if self.api_version >= 10 else {}
                    if self.motion_profile == 'tabletop-v10':
                        options.update(planning_scene=self.scene,held_name=self.held)
                    result = move_tabletop(self.scene.robot, args[0], checked_step,
                        cartesian_transfer=phase == 'transfer', motion_profile=self.motion_profile,
                        held_object=self.held is not None, **options)
            event.update(status='completed', details=result)
            return result if method not in ACTIONS else None
        except (ValueError, RuntimeError, p.error) as exc:
            self.failed = True
            event['error'] = str(exc)
            from softwares.primitives.column_path import MotionPlanningError
            if isinstance(exc,MotionPlanningError):
                event['controller_intervention'] = exc.record
            raise
        finally:
            event['end_step'] = self.steps

    def outcome(self) -> dict:
        score = dict(goal_success='unknown', reason='no_adopted_task_scorer', physical_safety='unknown')
        if self.sample_initial is not None and self.score_outcome:
            score = score_sample_episode(self.contract, self.sample_initial, [r['sample'] for r in self.trace], self.steps)
        return dict(task_score=score, attempted_actions=self.actions,
                    protected_manipulation_attempts=sum(bool(e.get('protected_manipulation_attempt')) for e in self.events),
                    legacy_contact_flag_steps=sum(any(c['legacy_forbidden'] for c in row['near_pairs']) for row in self.trace),
                    physical_safety='unknown')


def candidate_simulator(connection, *, data: dict, task_id: str, motion_profile: str = 'legacy-v1',
                        evaluation_version: str | None = None, api_version: int = 2,
                        public_reset_id: str | None = None, score_outcome: bool = True) -> None:
    scene = None
    try:
        scene = build_task_scene(data, task_id)
        reset = settle_scene(scene)
        if reset['status'] != 'passed':
            if public_reset_id is not None:
                connection.send(dict(initial=candidate_initial(scene), reset=reset))
                return
            raise RuntimeError('candidate reset failed')
        initial = candidate_initial(scene)
        bridge = CandidateBridge(scene, connection, reset['steps'], motion_profile=motion_profile,
                                 evaluation_version=evaluation_version, api_version=api_version,
                                 score_outcome=score_outcome)
        if data.get('primary_scoring_version') in ('task-checks-v2', 'task-checks-v3'):
            from simulate_lab.safety_observation import create_column_probes
            bridge.safety_probes = create_column_probes(scene)
        metadata = dict(adapter=ADAPTER_VERSION, scene_hash=canonical_hash(scene.specification),
                        reset_steps=reset['steps'], motion_profile=motion_profile)
        if api_version >= 3:
            metadata['policy_api_version'] = f'candidate-policy-api-v{api_version}'
        handshake = dict(initial=initial, physical_metadata=metadata)
        if public_reset_id is not None:
            from softwares.verifier.pairing import capture_public_snapshot
            handshake.update(reset=reset, public_snapshot=capture_public_snapshot(
                scene, reset_id=public_reset_id, evaluation_version=evaluation_version,
                api_version=api_version))
        connection.send(handshake)
        while True:
            request = connection.recv()
            if set(request) == {'finish'}:
                finish_error = None
                if request['finish'] and not bridge.failed:
                    # Original 960-step hard cap. Fixed across candidate tasks;
                    # no new family goal is invented as an early-stop condition.
                    try:
                        for _ in range(960):
                            bridge.step('final_settling')
                    except (ValueError, RuntimeError, p.error) as exc:
                        finish_error = str(exc)
                result = dict(final=candidate_initial(scene), events=bridge.events,
                              steps=bridge.reset_steps+bridge.steps, outcome=bridge.outcome())
                if finish_error is not None:
                    result.update(status='runtime_error', error=finish_error)
                connection.send(result)
                return
            try:
                result = bridge.call(request)
                response = dict(id=request['id'], result=result)
            except (ValueError, RuntimeError, p.error) as exc:
                response = dict(id=request['id'], error=str(exc))
            connection.send(dict(response, state=candidate_initial(scene)))
    finally:
        if scene is not None:
            scene.close()
        connection.close()


def execute_candidate(source: str, data: dict, task_id: str, initial: dict, sink=None,
                      *, motion_profile: str = 'legacy-v1', evaluation_version: str | None = None,
                      api_version: int = 2, expected_public_snapshot: dict | None = None,
                      score_outcome: bool = True) -> dict:
    """Reuse existing pinned container/language/limits; one execution, no retries."""
    if type(api_version) is not int or api_version not in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
        raise ValueError('Unsupported candidate API version')
    if type(score_outcome) is not bool:
        raise ValueError('score_outcome must be Boolean')
    if api_version >= 10 and motion_profile not in ('tabletop-v4','tabletop-v5','tabletop-v6','tabletop-v7','tabletop-v8','tabletop-v9','tabletop-v10'):
        raise ValueError(f'API{api_version} requires a versioned tabletop controller')
    if api_version == 16 and motion_profile not in ('tabletop-v7', 'tabletop-v8'):
        raise ValueError('API16 requires the tabletop-v7 or tabletop-v8 controller')
    if api_version == 17 and motion_profile not in ('tabletop-v8', 'tabletop-v9'):
        raise ValueError('API17 requires the tabletop-v8 or tabletop-v9 controller')
    if api_version == 18 and motion_profile != 'tabletop-v9':
        raise ValueError('API18 requires the tabletop-v9 controller')
    if api_version == 19 and motion_profile != 'tabletop-v10':
        raise ValueError('API19 requires the tabletop-v10 controller')
    if evaluation_version is not None:
        from experiments.baseline_contracts import VERSION
        if evaluation_version != VERSION or data.get('evaluation_version') != VERSION:
            raise ValueError('Explicit matching evaluation inputs required')
    pairing_check = None
    public_reset_id = None
    if expected_public_snapshot is not None:
        from softwares.verifier.pairing import compare_reset
        from softwares.verifier.snapshot import validate_snapshot
        if api_version not in (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19) or motion_profile not in ('tabletop-v4','tabletop-v5','tabletop-v6','tabletop-v7','tabletop-v8','tabletop-v9','tabletop-v10') or evaluation_version is None:
            raise ValueError('Paired public inputs require API v8/v9/v10 / tabletop-v4 evaluation')
        expected_public_snapshot = validate_snapshot(expected_public_snapshot, api_version=api_version)
        public_reset_id = expected_public_snapshot['reset_id']
        pairing_check = partial(compare_reset, initial, expected_public_snapshot, api_version=api_version)
    worker = Path(__file__).with_name('physical_policy_worker.py')
    validator = partial(validate_source, extended=True, contact_feedback=api_version == 3)
    worker_image = None
    controls = 'physical-policy-controls-v2'
    if api_version >= 4:
        from cap_agents.workflow_policy_worker import IMAGE, validate_source as validate_workflow
        worker = Path(__file__).with_name('workflow_policy_worker.py')
        validator, worker_image, controls = partial(validate_workflow, api_version=api_version), IMAGE, 'physical-policy-controls-v4'
    result = _execute_policy(source, expected_initial=initial, event_sink=sink,
        validator=validator,
        simulator_target=partial(candidate_simulator, data=data, task_id=task_id, motion_profile=motion_profile,
                                 evaluation_version=evaluation_version, api_version=api_version,
                                 public_reset_id=public_reset_id, score_outcome=score_outcome),
        worker_path=worker, wall_seconds=60, controls=controls, same_initial=same_candidate_initial,
        request_validator=partial(validate_candidate_request, api_version=api_version), language_version=api_version,
        worker_image=worker_image, pairing_check=pairing_check)
    if evaluation_version is not None:
        result['evaluation_version'] = evaluation_version
        result['evaluation_data_hash'] = canonical_hash(data)
    if api_version >= 19:
        result['controller_interventions'] = [dict(request_id=event['id'],**event['controller_intervention'])
            for event in result.get('events',[]) if 'controller_intervention' in event]
    if evaluation_version is not None and score_outcome:
        from experiments.baseline_contracts import evaluation_inputs, task_contract
        from experiments.baseline_scoring import score_episode
        catalogue, _ = evaluation_inputs()
        task = next(t for t in catalogue['tasks'] if t['id'] == task_id)
        result.setdefault('outcome', {})['evaluation'] = score_episode(task_contract(task, data), data, result)
    return result
