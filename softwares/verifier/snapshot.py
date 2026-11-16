"""Allowlisted copied public inputs and query replies for isolated preflight.

No simulator handles, callbacks, robot dispatch or generated-code evaluation enter
this module. All lengths are metres, world positions are XYZ, quaternions XYZW;
component/interior geometry is local to the asset origin. Queries never advance
physics. A proposed primitive makes every movable object's dynamics unknown.
"""
import math

from softwares.verifier.predicates import VerifierSetupError


SNAPSHOT_VERSION = 'verifier-public-input-v1'
_REQUIRED = frozenset(('version', 'reset_id', 'detect_objects', 'get_object_names',
                       'object_info', 'object_positions', 'task_context'))
_OPTIONAL = frozenset(('contact_samples', 'public_context'))
_INFO_FIELDS = frozenset((
    'id', 'asset', 'protected', 'movable', 'rgba', 'dimensions_m', 'components',
    'position_m', 'orientation_xyzw', 'com_position_m', 'center_of_mass_offset_m',
    'aabb_m', 'linear_velocity_m_s', 'angular_velocity_rad_s',
))
_TEXT_RULES = frozenset((
    'protected_objects', 'forbidden_release', 'placement_evaluation', 'scoring_version',
    'task_success_requirement', 'preservation', 'marker_meaning', 'policy_api_version',
    'contact_query',
))
_NUMBER_RULES = frozenset((
    'goal_margin_m', 'linear_speed_m_s', 'angular_speed_rad_s', 'upright_degrees',
    'preservation_translation_m', 'preservation_rotation_degrees', 'relative_gap_m',
    'selector_tie_m', 'marked_region_tolerance_m',
))
PUBLIC_RULE_FIELDS = _TEXT_RULES | _NUMBER_RULES | frozenset((
    'action_budget', 'stable_window_steps', 'workspace_m', 'object_com_workspace_xy_m',
    'workflow_limits',
))


class CommonRejection(ValueError):
    """A copied API request fails an existing common lookup/graspability check."""

    def __init__(self, code: str, object_id: str | None = None) -> None:
        self.code = code
        self.object_id = object_id
        super().__init__(code)


class UnresolvedObservation(ValueError):
    """A public query needs unmeasured or post-action physical evidence."""

    def __init__(self, code: str, object_id: str | None = None) -> None:
        self.code = code
        self.object_id = object_id
        super().__init__(code)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise VerifierSetupError(message)


def _finite(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def _copy_json(value: object) -> object:
    """Normalize public API tuples without arbitrary conversion/stringification."""
    if type(value) in (str, bool, type(None)):
        return value
    if type(value) in (int, float):
        _require(_finite(value), 'public observations must contain finite numbers')
        return value
    if type(value) in (tuple, list):
        return [_copy_json(item) for item in value]
    if type(value) is dict:
        _require(all(type(key) is str for key in value), 'public record keys must be strings')
        return {key: _copy_json(item) for key, item in value.items()}
    raise VerifierSetupError('public observations must contain JSON values only')


def _vector(value: object, size: int, label: str, *, positive: bool = False) -> None:
    _require(type(value) is list and len(value) == size
             and all(_finite(item) for item in value), label+': finite numeric vector required')
    if positive:
        _require(all(item > 0 for item in value), label+': dimensions must be positive')


def _intervals(value: object, size: int, label: str) -> None:
    _require(type(value) is list and len(value) == size, label+': axis intervals required')
    for interval in value:
        _vector(interval, 2, label)
        _require(interval[0] <= interval[1], label+': inverted interval')


def _component(component: object) -> None:
    _require(type(component) is dict, 'component must be a public record')
    kind = component.get('kind')
    shape_fields = {'box': {'half_extents_m'}, 'sphere': {'radius_m'},
                    'cylinder': {'radius_m', 'height_m'}}
    _require(type(kind) is str and kind in shape_fields, 'unsupported public component kind')
    _require(set(component) == {'kind', 'center_m'} | shape_fields[kind],
             'component has missing or non-public fields')
    _vector(component['center_m'], 3, 'component center')
    if kind == 'box':
        _vector(component['half_extents_m'], 3, 'box half extents', positive=True)
    else:
        for field in shape_fields[kind]:
            _require(_finite(component[field]) and component[field] > 0,
                     'component dimensions must be positive finite numbers')


def _object_info(name: str, info: object, api_version: int) -> None:
    _require(type(info) is dict and _INFO_FIELDS <= set(info)
             and set(info) <= _INFO_FIELDS | {'usable_interior_m'},
             'object info has missing or non-public fields')
    _require(info['id'] == name and type(info['id']) is str,
             'object info identity does not match inventory')
    _require(type(info['asset']) is str and bool(info['asset']), 'public asset ID required')
    _require(type(info['protected']) is bool and type(info['movable']) is bool,
             'protected and movable must be explicit Booleans')
    _vector(info['rgba'], 4, 'rgba')
    _require(all(0 <= item <= 1 for item in info['rgba']), 'rgba must lie in [0, 1]')
    _vector(info['dimensions_m'], 3, 'object dimensions', positive=True)
    for field in ('position_m', 'com_position_m', 'center_of_mass_offset_m',
                  'linear_velocity_m_s', 'angular_velocity_rad_s'):
        _vector(info[field], 3, field)
    _vector(info['orientation_xyzw'], 4, 'orientation quaternion')
    _require(abs(math.hypot(*info['orientation_xyzw']) - 1) <= 1e-6,
             'orientation quaternion must be unit length')
    aabb = info['aabb_m']
    _require(type(aabb) is list and len(aabb) == 2, 'AABB must contain two world corners')
    for corner in aabb:
        _vector(corner, 3, 'AABB corner')
    _require(all(low <= high for low, high in zip(*aabb)), 'inverted world AABB')
    _require(type(info['components']) is list and bool(info['components']),
             'public shape components required')
    for component in info['components']:
        _component(component)
    if 'usable_interior_m' in info:
        _intervals(info['usable_interior_m'], 3, 'local usable interior')
    if (api_version >= 9 and info['asset'] == 'plate' and not info['movable']
            and all(abs(q) < 1e-6 for q in info['orientation_xyzw'][:2])):
        _require('usable_interior_m' in info, 'API9 horizontal plate support geometry is required')


def _context(context: object, api_version: int) -> None:
    _require(type(context) is dict and set(context) == {'rules', 'regions'},
             'public task context must contain exactly rules and regions')
    rules = context['rules']
    _require(type(rules) is dict and 'action_budget' in rules
             and set(rules) <= PUBLIC_RULE_FIELDS, 'missing or non-public task rules')
    _require(type(rules['action_budget']) is int and 0 <= rules['action_budget'] <= 32,
             'public action budget must be an integer in [0, 32]')
    for key in _TEXT_RULES & rules.keys():
        _require(type(rules[key]) is str, 'public textual rule must be a string')
    for key in _NUMBER_RULES & rules.keys():
        _require(_finite(rules[key]) and rules[key] >= 0,
                 'public numeric rule must be finite and nonnegative')
    if 'stable_window_steps' in rules:
        _require(type(rules['stable_window_steps']) is int and rules['stable_window_steps'] > 0,
                 'stable observation window must be a positive integer')
    if 'workspace_m' in rules and rules['workspace_m'] is not None:
        _intervals(rules['workspace_m'], 3, 'public workspace')
    if 'object_com_workspace_xy_m' in rules:
        _intervals(rules['object_com_workspace_xy_m'], 2, 'object COM workspace')
    if 'workflow_limits' in rules:
        _require(rules['workflow_limits'] == dict(loop_iterations=128, action_calls=32,
                  api_calls=64, function_invocations=128, active_frames=8),
                 'public workflow limits disagree with common controls')
    if 'policy_api_version' in rules:
        _require(rules['policy_api_version'] == f'candidate-policy-api-v{api_version}',
                 'public policy API version disagrees with selected API')
    regions = context['regions']
    _require(type(regions) is list, 'public regions must be a list')
    seen = set()
    for region in regions:
        _require(type(region) is dict
                 and set(region) == {'id', 'bounds_m', 'role', 'collision_geometry'},
                 'region has missing or non-public fields')
        name = region['id']
        _require(type(name) is str and bool(name) and name not in seen,
                 'unique public region IDs required')
        seen.add(name)
        _require(region['role'] in ('target', 'forbidden') and region['collision_geometry'] is False,
                 'invalid public region role or collision metadata')
        _intervals(region['bounds_m'], 2, 'world XY region')


def validate_snapshot(snapshot: dict, *, api_version: int = 8) -> dict:
    """Validate and detach the complete finite public snapshot before preflight.

    Optional ``public_context`` is a consistency check and is dropped in the
    canonical result. ``contact_samples`` defaults to an empty measured subset;
    absence is unknown. No source, category, goal or expected handling is accepted.
    """
    _require(type(api_version) is int and api_version in (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19), 'unsupported verifier API version')
    _require(type(snapshot) is dict and _REQUIRED <= set(snapshot)
             and set(snapshot) <= _REQUIRED | _OPTIONAL,
             'snapshot has missing or non-public fields')
    try:
        copied = _copy_json(snapshot)
    except RecursionError as exc:
        raise VerifierSetupError('public snapshot must be an acyclic JSON record') from exc
    _require(copied['version'] == SNAPSHOT_VERSION, 'unsupported public snapshot version')
    _require(type(copied['reset_id']) is str and bool(copied['reset_id']), 'reset binding required')
    names = copied['detect_objects']
    _require(type(names) is list and all(type(name) is str and name and name != 'table' for name in names)
             and len(set(names)) == len(names), 'ordered unique public object IDs required')
    _require(copied['get_object_names'] == [*names, 'table'],
             'public inventories disagree about IDs/order/table sentinel')
    infos, positions = copied['object_info'], copied['object_positions']
    _require(type(infos) is dict and set(infos) == set(names), 'object info inventory mismatch')
    _require(type(positions) is dict and set(positions) == {*names, 'table'},
             'object position inventory mismatch')
    _vector(positions['table'], 3, 'table position sentinel')
    _require(positions['table'] == [.25, 0, 0], 'invalid legacy table position sentinel')
    for name in names:
        _object_info(name, infos[name], api_version)
        _vector(positions[name], 3, 'public object COM')
        _require(positions[name] == infos[name]['com_position_m'], 'contradictory public COM copies')
    _context(copied['task_context'], api_version)
    if 'public_context' in copied:
        _context(copied['public_context'], api_version)
        _require(copied['public_context'] == copied['task_context'], 'contradictory public task contexts')
        del copied['public_context']
    contacts = copied.setdefault('contact_samples', {})
    _require(type(contacts) is dict and set(contacts) <= {*names, 'table'}
             and all(type(value) is bool for value in contacts.values()),
             'contact samples must be measured Booleans for existing IDs')
    return copied


def copied_reply(snapshot: dict, method: str, args: list, *, after_action: bool) -> object:
    """Reply from a validated detached snapshot; never update it or dispatch.

    The supervisor applies shared schema/coordinate/resource guards first, then
    these common lookup/graspability checks, then experimental rules. The caller
    flips ``after_action`` after every proposed primitive, regardless of target.
    """
    arities = {'detect_objects': 0, 'get_object_names': 0, 'get_task_context': 0,
               'get_object_position': 1, 'get_object_info': 1, 'has_two_finger_contact': 1,
               'move_tcp': 1, 'close_gripper': 1, 'open_gripper': 0}
    if (type(method) is not str or method not in arities or type(args) is not list
            or len(args) != arities[method]):
        raise CommonRejection('invalid_method_or_signature')
    _require(type(after_action) is bool, 'copied-state action flag must be Boolean')
    if method in ('detect_objects', 'get_object_names'):
        return _copy_json(snapshot[method])
    if method == 'get_task_context':
        return _copy_json(snapshot['task_context'])
    if method in ('move_tcp', 'open_gripper'):
        return None
    name = args[0]
    if type(name) is not str:
        raise CommonRejection('object_id_must_be_string')
    if name != 'table' and name not in snapshot['object_info']:
        raise CommonRejection('unknown_object', name)
    if method == 'get_object_info' and name == 'table':
        raise CommonRejection('unsupported_table_info', name)
    if method == 'close_gripper':
        if name == 'table' or not snapshot['object_info'][name]['movable']:
            raise CommonRejection('fixed_object_not_graspable', name)
        return None
    if method == 'has_two_finger_contact':
        if after_action:
            raise UnresolvedObservation('post_action_contact', name)
        if name not in snapshot['contact_samples']:
            raise UnresolvedObservation('unmeasured_initial_contact', name)
        return snapshot['contact_samples'][name]
    if name != 'table' and after_action and snapshot['object_info'][name]['movable']:
        code = 'post_action_position' if method == 'get_object_position' else 'post_action_object_info'
        raise UnresolvedObservation(code, name)
    if method == 'get_object_position':
        return _copy_json(snapshot['object_positions'][name])
    return _copy_json(snapshot['object_info'][name])
