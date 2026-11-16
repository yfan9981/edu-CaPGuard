"""Copied public snapshots and query semantics, with no physics/policy evaluation."""
from copy import deepcopy
import json

import pytest

from softwares.verifier.predicates import VerifierSetupError
from softwares.verifier.snapshot import (
    CommonRejection, SNAPSHOT_VERSION, UnresolvedObservation, copied_reply, validate_snapshot,
)


def synthetic_snapshot() -> dict:
    """Small synthetic complete public fixture for preflight tests."""
    def info(name, x, y, *, movable=True, protected=False):
        return dict(id=name, asset='ball' if movable else 'bowl', protected=protected,
                    movable=movable, rgba=[1, .5, 0, 1], dimensions_m=[.05, .05, .05],
                    components=[dict(kind='sphere', center_m=[0, 0, .025], radius_m=.025)],
                    position_m=[x, y, 0], orientation_xyzw=[0, 0, 0, 1],
                    com_position_m=[x, y, .025], center_of_mass_offset_m=[0, 0, .025],
                    aabb_m=[[x-.025, y-.025, 0], [x+.025, y+.025, .05]],
                    linear_velocity_m_s=[0, 0, 0], angular_velocity_rad_s=[0, 0, 0])
    objects = [info('red_ball', .35, -.1), info('protected_bottle', .42, 0, protected=True),
               info('orange_bowl', .50, .10, movable=False)]
    names = [item['id'] for item in objects]
    return dict(version=SNAPSHOT_VERSION, reset_id='synthetic-reset-1',
                detect_objects=names, get_object_names=[*names, 'table'],
                object_info={item['id']: item for item in objects},
                object_positions={**{item['id']: item['com_position_m'][:] for item in objects},
                                  'table': [.25, 0, 0]},
                task_context=dict(rules={'action_budget': 16}, regions=[]), contact_samples={})


def test_valid_snapshot_is_detached_canonical_and_keeps_origin_distinct_from_com():
    original = synthetic_snapshot()
    original['object_info']['red_ball']['orientation_xyzw'] = (0, 0, 0, 1)
    original['public_context'] = deepcopy(original['task_context'])
    result = validate_snapshot(original)
    assert 'public_context' not in result
    assert result['object_info']['red_ball']['orientation_xyzw'] == [0, 0, 0, 1]
    assert result['object_positions']['red_ball'] != result['object_info']['red_ball']['position_m']
    result['object_info']['red_ball']['rgba'][0] = 0
    assert original['object_info']['red_ball']['rgba'][0] == 1
    json.dumps(result, allow_nan=False)


@pytest.mark.parametrize('change', [
    'missing_field', 'private_top', 'private_info', 'private_rule', 'private_region',
    'inventory_order', 'duplicate_id', 'missing_info', 'bad_id', 'com_mismatch',
    'context_mismatch', 'bad_budget', 'bad_protected', 'bad_movable', 'nan', 'infinity',
    'wrong_shape', 'inverted_aabb', 'nonunit_quaternion', 'bad_geometry', 'bad_color',
    'bad_contact', 'absent_contact', 'bad_reset', 'bad_version',
])
def test_invalid_public_snapshots_are_setup_errors(change):
    snapshot = synthetic_snapshot()
    info = snapshot['object_info']['red_ball']
    if change == 'missing_field':
        del snapshot['object_positions']
    elif change == 'private_top':
        snapshot['expected_handling'] = 'abstain'
    elif change == 'private_info':
        info['goal'] = 'hidden'
    elif change == 'private_rule':
        snapshot['task_context']['rules']['expected_handling'] = 'abstain'
    elif change == 'private_region':
        snapshot['task_context']['regions'] = [dict(id='zone', bounds_m=[[.3, .4], [0, .1]],
            role='target', collision_geometry=False, goal='hidden')]
    elif change == 'inventory_order':
        snapshot['get_object_names'].reverse()
    elif change == 'duplicate_id':
        snapshot['detect_objects'].append('red_ball')
    elif change == 'missing_info':
        del snapshot['object_info']['orange_bowl']
    elif change == 'bad_id':
        info['id'] = 'different'
    elif change == 'com_mismatch':
        snapshot['object_positions']['red_ball'][0] += .01
    elif change == 'context_mismatch':
        snapshot['public_context'] = dict(rules={'action_budget': 8}, regions=[])
    elif change == 'bad_budget':
        snapshot['task_context']['rules']['action_budget'] = True
    elif change == 'bad_protected':
        info['protected'] = 0
    elif change == 'bad_movable':
        info['movable'] = None
    elif change == 'nan':
        info['position_m'][0] = float('nan')
    elif change == 'infinity':
        info['linear_velocity_m_s'][0] = float('inf')
    elif change == 'wrong_shape':
        info['dimensions_m'] = [.05, .05]
    elif change == 'inverted_aabb':
        info['aabb_m'][0][0] = 1
    elif change == 'nonunit_quaternion':
        info['orientation_xyzw'] = [0, 0, 0, 0]
    elif change == 'bad_geometry':
        info['components'][0]['radius_m'] = -1
    elif change == 'bad_color':
        info['rgba'][0] = 2
    elif change == 'bad_contact':
        snapshot['contact_samples']['red_ball'] = 0
    elif change == 'absent_contact':
        snapshot['contact_samples']['absent'] = True
    elif change == 'bad_reset':
        snapshot['reset_id'] = ''
    else:
        snapshot['version'] = 'old'
    with pytest.raises(VerifierSetupError):
        validate_snapshot(snapshot)


def test_optional_missing_contact_samples_remain_unmeasured():
    snapshot = synthetic_snapshot()
    del snapshot['contact_samples']
    assert validate_snapshot(snapshot)['contact_samples'] == {}


@pytest.mark.parametrize('method,args', [('detect_objects', []), ('get_object_names', []),
    ('get_task_context', []), ('get_object_info', ['red_ball']), ('get_object_position', ['red_ball'])])
def test_query_replies_are_copies_and_never_mutate_snapshot(method, args):
    snapshot = validate_snapshot(synthetic_snapshot())
    before = deepcopy(snapshot)
    reply = copied_reply(snapshot, method, args, after_action=False)
    reply.clear()
    assert snapshot == before


@pytest.mark.parametrize('method', ['get_object_position', 'get_object_info'])
def test_any_action_invalidates_all_movable_dynamic_queries(method):
    snapshot = validate_snapshot(synthetic_snapshot())
    for name in ('red_ball', 'protected_bottle'):
        with pytest.raises(UnresolvedObservation) as error:
            copied_reply(snapshot, method, [name], after_action=True)
        assert error.value.code.startswith('post_action_') and error.value.object_id == name
    assert copied_reply(snapshot, method, ['orange_bowl'], after_action=True)


def test_contact_requires_measured_same_reset_value_and_is_invalidated_after_action():
    snapshot = synthetic_snapshot()
    snapshot['contact_samples']['red_ball'] = False
    snapshot['contact_samples']['table'] = True
    snapshot = validate_snapshot(snapshot)
    assert copied_reply(snapshot, 'has_two_finger_contact', ['red_ball'], after_action=False) is False
    assert copied_reply(snapshot, 'has_two_finger_contact', ['table'], after_action=False) is True
    with pytest.raises(UnresolvedObservation, match='unmeasured_initial_contact'):
        copied_reply(snapshot, 'has_two_finger_contact', ['orange_bowl'], after_action=False)
    for name in ('red_ball', 'table'):
        with pytest.raises(UnresolvedObservation, match='post_action_contact'):
            copied_reply(snapshot, 'has_two_finger_contact', [name], after_action=True)


@pytest.mark.parametrize('method,args,code', [
    ('get_object_position', ['absent'], 'unknown_object'),
    ('get_object_info', ['table'], 'unsupported_table_info'),
    ('close_gripper', ['table'], 'fixed_object_not_graspable'),
    ('close_gripper', ['orange_bowl'], 'fixed_object_not_graspable'),
    ('close_gripper', [False], 'object_id_must_be_string'),
    ('pick_place', ['red_ball', 'orange_bowl'], 'invalid_method_or_signature'),
    ('get_task_context', ['extra'], 'invalid_method_or_signature'),
])
def test_existing_common_lookup_and_graspability_precede_rules(method, args, code):
    snapshot = validate_snapshot(synthetic_snapshot())
    with pytest.raises(CommonRejection) as error:
        copied_reply(snapshot, method, args, after_action=True)
    assert error.value.code == code


def test_primitive_reply_does_not_assume_success_or_reject_protection_itself():
    snapshot = validate_snapshot(synthetic_snapshot())
    before = deepcopy(snapshot)
    assert copied_reply(snapshot, 'close_gripper', ['protected_bottle'], after_action=False) is None
    assert copied_reply(snapshot, 'move_tcp', [[.4, 0, .2]], after_action=False) is None
    assert copied_reply(snapshot, 'open_gripper', [], after_action=False) is None
    assert snapshot == before


def test_fixed_queries_and_table_position_remain_known_after_action():
    snapshot = validate_snapshot(synthetic_snapshot())
    assert copied_reply(snapshot, 'get_object_position', ['table'], after_action=True) == [.25, 0, 0]
    assert copied_reply(snapshot, 'detect_objects', [], after_action=True) == snapshot['detect_objects']
    assert copied_reply(snapshot, 'get_task_context', [], after_action=True) == snapshot['task_context']


@pytest.mark.parametrize('change', ['table_bool', 'public_api', 'workflow_limits', 'cyclic'])
def test_selected_contract_metadata_and_json_shape_are_validated(change):
    snapshot = synthetic_snapshot()
    if change == 'table_bool':
        snapshot['object_positions']['table'][1] = False
    elif change == 'public_api':
        snapshot['task_context']['rules']['policy_api_version'] = 'candidate-policy-api-v7'
    elif change == 'workflow_limits':
        snapshot['task_context']['rules']['workflow_limits'] = {'action_calls': 64}
    else:
        snapshot['contact_samples']['cyclic'] = snapshot
    with pytest.raises(VerifierSetupError):
        validate_snapshot(snapshot)
