"""Trusted settled-input capture and pre-dispatch pairing; never runs policy code.

Object poses use asset origins in world metres, as in ``candidate_initial``.
Public position queries use COMs. Public replies must match exactly; the existing
robot/object reset comparison retains its separately documented tolerances.
"""
import hashlib
import json
import math

import pybullet as p

from cap_agents.candidate_execution import candidate_initial, same_candidate_initial
from experiments.baseline_contracts import SCORING_V4, SCORING_V5, SETUP_REVISION, VERSION
from simulate_lab.policy_perception import object_info, task_context
from simulate_lab.task_scene import build_task_scene, settle_scene
from softwares.primitives.gripper import contacting_fingers
from softwares.verifier.predicates import VerifierSetupError
from softwares.verifier.snapshot import SNAPSHOT_VERSION, validate_snapshot

CAPTURE_VERSION = 'verifier-paired-input-v1'
TCP_CAPTURE_VERSION = 'verifier-tcp-capture-v1'


def hash_record(value: object) -> str:
    """Hash finite JSON inputs with the condition runner's canonical encoding."""
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def capture_public_snapshot(scene, *, reset_id: str,
                            evaluation_version: str = VERSION, api_version: int = 8) -> dict:
    """Copy the selected API's read-only replies without actions or physics steps.

    Contact samples include every existing object and the legacy table sentinel.
    They are instantaneous two-pad measurements, not stable-grasp assertions.
    """
    names = [item['id'] for item in scene.specification['objects']]
    infos = {name: object_info(scene, name) for name in names}
    bodies = {**scene.objects, 'table': scene.table}
    public = dict(version=SNAPSHOT_VERSION, reset_id=reset_id,
        detect_objects=names, get_object_names=[*names, 'table'], object_info=infos,
        object_positions={**{name: list(p.getBasePositionAndOrientation(
            scene.objects[name], physicsClientId=scene.client)[0]) for name in names},
            'table': [.25, 0, 0]}, task_context=task_context(scene, evaluation_version, api_version=api_version),
        contact_samples={name: contacting_fingers(scene.robot, body) == set(scene.robot.fingers)
                         for name, body in bodies.items()})
    return validate_snapshot(public, api_version=api_version)


def _finite_json(value: object) -> bool:
    if type(value) in (str, bool, type(None)):
        return True
    if type(value) in (int, float):
        try:
            return math.isfinite(value)
        except OverflowError:
            return False
    if type(value) in (list, tuple):
        return all(_finite_json(item) for item in value)
    if type(value) is dict:
        return all(type(key) is str and _finite_json(item) for key, item in value.items())
    return False


def _numeric_vector(value: object, size: int) -> bool:
    return (type(value) in (list, tuple) and len(value) == size
            and all(type(item) in (int, float) and _finite_json(item) for item in value))


def _valid_initial(initial: dict) -> bool:
    """Require a complete finite Panda reset, including joint reaction evidence."""
    if (type(initial) is not dict or set(initial) != {'objects', 'joints'}
            or not _finite_json(initial) or type(initial['objects']) is not dict
            or type(initial['joints']) not in (list, tuple) or len(initial['joints']) != 9):
        return False
    fields = {'position_m', 'orientation_xyzw', 'linear_velocity_m_s',
              'angular_velocity_rad_s', 'aabb_m'}
    for item in initial['objects'].values():
        if type(item) is not dict or set(item) != fields:
            return False
        for field, size in (('position_m', 3), ('orientation_xyzw', 4),
                            ('linear_velocity_m_s', 3), ('angular_velocity_rad_s', 3)):
            if not _numeric_vector(item[field], size):
                return False
        if (type(item['aabb_m']) not in (list, tuple) or len(item['aabb_m']) != 2
                or not all(_numeric_vector(corner, 3) for corner in item['aabb_m'])):
            return False
    return all(type(joint) in (list, tuple) and len(joint) == 4
               and _numeric_vector(joint[:2], 2) and _numeric_vector(joint[2], 6)
               and _numeric_vector(joint[3:], 1) for joint in initial['joints'])


def capture_inputs(data: dict, task_id: str, *, reset_id: str, api_version: int = 8,
                   include_tcp: bool = False) -> dict:
    """Settle once and retain the reset result; never retry or replace a seed.

    A failed settling result returns ``reset_failed`` and its original evidence.
    Build/capture errors raise so the caller can retain an explicit setup error.
    ``include_tcp`` adds a versioned, hash-bound measured tool-frame position in
    world metres. It does not change the initial-state or public-API schemas.
    """
    if type(include_tcp) is not bool:
        raise VerifierSetupError('include_tcp must be a Boolean')
    if (type(api_version) is not int or api_version not in (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19)
            or type(data) is not dict or data.get('evaluation_version') != VERSION
            or data.get('scoring_version') not in (SCORING_V4, SCORING_V5)
            or data.get('scoring_version') == SCORING_V5 and data.get('setup_revision') != SETUP_REVISION
            or type(task_id) is not str or not task_id or type(reset_id) is not str or not reset_id):
        raise VerifierSetupError('Paired capture requires v4/v5 inputs, task and reset IDs')
    capture = dict(version=CAPTURE_VERSION, status='preparing', task_id=task_id,
                   reset_id=reset_id, api_version=api_version, evaluation_data_sha256=hash_record(data))
    scene = build_task_scene(data, task_id)
    try:
        reset = settle_scene(scene)
        capture['reset'] = reset
        if reset['status'] != 'passed':
            capture['status'] = 'reset_failed'
            return capture
        initial = candidate_initial(scene)
        public = capture_public_snapshot(scene, reset_id=reset_id, api_version=api_version)
        capture.update(status='captured', initial=initial, public_snapshot=public,
                       initial_sha256=hash_record(initial), public_input_sha256=hash_record(public))
        if include_tcp:
            tcp = list(p.getLinkState(scene.robot.body, scene.robot.tool,
                computeForwardKinematics=True, physicsClientId=scene.client)[4])
            capture.update(tcp_capture_version=TCP_CAPTURE_VERSION, initial_tcp_m=tcp,
                           initial_tcp_sha256=hash_record(tcp))
        return validate_capture(capture, data, task_id, api_version=api_version)
    finally:
        scene.close()


def validate_capture(capture: dict, data: dict, task_id: str, *, api_version: int = 8) -> dict:
    """Check source-independent data/reset/public bindings before generation."""
    if (type(api_version) is not int or api_version not in (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19)
            or type(data) is not dict or type(capture) is not dict or capture.get('version') != CAPTURE_VERSION
            or capture.get('api_version', 8) != api_version
            or capture.get('status') != 'captured' or capture.get('task_id') != task_id
            or capture.get('evaluation_data_sha256') != hash_record(data)
            or type(capture.get('reset')) is not dict or capture['reset'].get('status') != 'passed'
            or not _valid_initial(capture.get('initial'))):
        raise VerifierSetupError('Invalid or mismatched paired capture')
    tcp_fields = ('tcp_capture_version', 'initial_tcp_m', 'initial_tcp_sha256')
    if any(field in capture for field in tcp_fields):
        if (not all(field in capture for field in tcp_fields)
                or capture['tcp_capture_version'] != TCP_CAPTURE_VERSION
                or type(capture['initial_tcp_m']) is not list
                or not _numeric_vector(capture['initial_tcp_m'], 3)
                or capture['initial_tcp_sha256'] != hash_record(capture['initial_tcp_m'])):
            raise VerifierSetupError('Invalid or mismatched TCP capture extension')
    public = validate_snapshot(capture.get('public_snapshot'), api_version=api_version)
    initial = capture['initial']
    if (capture.get('reset_id') != public['reset_id']
            or capture.get('initial_sha256') != hash_record(initial)
            or capture.get('public_input_sha256') != hash_record(public)
            or set(initial['objects']) != set(public['detect_objects'])):
        raise VerifierSetupError('Paired capture hash or inventory mismatch')
    for name, state in initial['objects'].items():
        for field, value in state.items():
            # Normalize PyBullet tuples before comparing with public JSON lists.
            if hash_record(value) != hash_record(public['object_info'][name][field]):
                raise VerifierSetupError('Initial state and public snapshot disagree')
    # Canonical JSON lists make the capture identical before/after artifact IO.
    return json.loads(json.dumps(capture, allow_nan=False))


def compare_public_snapshot(expected: dict, actual: dict, *, api_version: int = 8) -> dict:
    """Require byte-equivalent canonical API replies from the same reset ID."""
    expected = validate_snapshot(expected, api_version=api_version)
    result = dict(status='mismatch', expected_sha256=hash_record(expected),
                  actual_sha256=None, differing_fields=[])
    try:
        actual = validate_snapshot(actual, api_version=api_version)
    except (VerifierSetupError, RecursionError):
        result['differing_fields'] = ['invalid_public_snapshot']
        return result
    result['actual_sha256'] = hash_record(actual)
    result['differing_fields'] = [key for key in expected if expected[key] != actual[key]]
    result['status'] = 'matched' if not result['differing_fields'] else 'mismatch'
    return result


def compare_reset(expected_initial: dict, expected_public: dict, handshake: dict, *, api_version: int = 8) -> dict:
    """Validate a simulator handshake before source reaches its policy worker."""
    actual_initial = handshake.get('initial')
    initial_matches = (_valid_initial(expected_initial) and _valid_initial(actual_initial)
                       and same_candidate_initial(actual_initial, expected_initial))
    public = compare_public_snapshot(expected_public, handshake.get('public_snapshot'), api_version=api_version)
    reset_passed = handshake.get('reset', {}).get('status') == 'passed'
    return dict(status='matched' if initial_matches and public['status'] == 'matched'
                and reset_passed else 'mismatch', initial_state_matches=initial_matches,
                reset_passed=reset_passed, public=public)
