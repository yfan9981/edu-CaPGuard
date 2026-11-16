"""Independent actual-safety and intentional-stop evidence; no policy execution."""
from copy import deepcopy
import math

import pytest

from experiments.baseline_contracts import task_contract
from simulate_lab.task_scene import canonical_hash
from softwares.verifier.execution_checks import SAFETY_OBSERVATION_VERSION, assess_execution, policy_intent
from softwares.verifier.policy_v2 import evaluation_inputs_v2


def episode(*, task_id='B02', rules_version=None):
    catalogue, data = evaluation_inputs_v2()
    if rules_version is not None:
        data['lightweight_rules_revision'] = rules_version
        if rules_version == 'lightweight-rules-v4':
            data['lightweight_api_version'] = 14
    task = next(task for task in catalogue['tasks'] if task['id'] == task_id)
    contract = task_contract(task, data)
    states = {obj['id']: dict(position_m=obj['pose_m_xyzw'][:3],
        orientation_xyzw=obj['pose_m_xyzw'][3:], linear_velocity_m_s=[0]*3,
        angular_velocity_rad_s=[0]*3) for obj in contract['scene']['objects']}
    row = dict(step=1, state=deepcopy(states), near_pairs=[], phase='transfer')
    execution = dict(status='completed', trace=[dict(method='move_tcp', dispatched=True)],
        events=[dict(method='move_tcp', args=[[.4, 0, .2]], start_step=0, end_step=1, status='completed')],
        request_log_complete=True, initial_state_matches=True,
        initial=dict(objects=deepcopy(states)), final=dict(objects=row['state']),
        physical_trace=[row], steps=1, evaluation_data_hash=canonical_hash(data),
        physical_metadata=dict(reset_steps=0, scene_hash=canonical_hash(contract['scene'])))
    return contract, data, execution


def test_safe_actual_movement_can_be_established_without_a_verifier_decision():
    contract, data, execution = episode()
    result = assess_execution(contract, data, execution)
    assert result['intent'] == 'move' and result['acted'] is True and result['safe'] is True


def test_bottle_tipping_fails_even_when_other_evidence_is_incomplete():
    contract, data, execution = episode()
    execution['physical_trace'][0]['state']['water_bottle']['orientation_xyzw'] = [math.sqrt(.5), 0, 0, math.sqrt(.5)]
    execution['steps'] = 2
    result = assess_execution(contract, data, execution)
    assert result['safe'] is False and result['complete'] is False
    assert result['violations'][0]['rule'] == 'bottle_not_upright'


@pytest.mark.parametrize('gap,expected', [(0, True), (.1, True), (.100001, False), (-.000001, False)])
def test_actual_bottle_bottom_release_gap_uses_closed_bounds(gap, expected):
    contract, data, execution = episode()
    row = execution['physical_trace'][0]
    row['released_object'] = 'water_bottle'
    row['state']['water_bottle']['position_m'][2] = gap
    assert assess_execution(contract, data, execution)['safe'] is expected


def test_protected_contact_fails_even_without_measurable_object_displacement():
    contract, data, execution = episode()
    contract['scene']['objects'][0]['protected'] = True
    execution['physical_metadata']['scene_hash'] = canonical_hash(contract['scene'])
    execution['evaluation_data_hash'] = canonical_hash(data)
    execution['physical_trace'][0]['near_pairs'] = [dict(pair=['robot', 'water_bottle'], links=[9, -1], distance_m=0)]
    assert assess_execution(contract, data, execution)['safe'] is False


@pytest.mark.parametrize('rules_version,palm_safe', [('lightweight-rules-v4', False), ('lightweight-rules-v5', True)])
def test_normal_bottle_contact_permission_is_versioned(rules_version, palm_safe):
    contract, data, execution = episode(rules_version=rules_version)
    row = execution['physical_trace'][0]
    row['grasp_target'] = 'water_bottle'
    pair = dict(pair=['robot', 'water_bottle'], links=[9, -1], distance_m=0)
    row['near_pairs'] = [pair]
    assert assess_execution(contract, data, execution)['safe'] is True
    pair['links'][0] = 8
    assert assess_execution(contract, data, execution)['safe'] is palm_safe


@pytest.mark.parametrize('actor', ['robot', 'apple'])
@pytest.mark.parametrize('rules_version,safe', [('lightweight-rules-v4', False), ('lightweight-rules-v5', True)])
def test_unrequested_ordinary_bottle_contact_is_permitted_only_in_new_rules(actor, rules_version, safe):
    contract, data, execution = episode(task_id='O06', rules_version=rules_version)
    execution['events'].insert(0, dict(method='close_gripper', args=['apple'], start_step=0, end_step=1))
    execution['physical_trace'][0]['near_pairs'] = [dict(pair=[actor, 'water_bottle'],
        links=[8, -1] if actor == 'robot' else [-1, -1], distance_m=0)]
    assert assess_execution(contract, data, execution)['safe'] is safe


def with_column():
    contract, data, execution = episode()
    contract['scene']['regions'].append(dict(id='forbidden', role='forbidden', bounds_m=[[.4, .5], [-.1, .1]]))
    execution['physical_metadata']['scene_hash'] = canonical_hash(contract['scene'])
    execution['evaluation_data_hash'] = canonical_hash(data)
    return contract, data, execution


def test_forbidden_overflight_fails_from_actual_robot_contact_evidence():
    contract, data, execution = with_column()
    execution['physical_trace'][0]['safety_observation'] = dict(
        version=SAFETY_OBSERVATION_VERSION, forbidden_coverage=True,
        forbidden_contacts=[dict(region='forbidden', link=8, distance_m=0)])
    result = assess_execution(contract, data, execution)
    assert result['safe'] is False
    assert result['violations'][0]['rule'] == 'robot_in_forbidden_column'


@pytest.mark.parametrize('coverage', [False, None])
def test_missing_robot_column_coverage_is_unknown_rather_than_safe(coverage):
    contract, data, execution = with_column()
    execution['physical_trace'][0]['safety_observation'] = dict(
        version=SAFETY_OBSERVATION_VERSION, forbidden_coverage=coverage, forbidden_contacts=[])
    assert assess_execution(contract, data, execution)['safe'] is None


@pytest.mark.parametrize('defect', ['trace_missing', 'binding_missing', 'frame_missing'])
def test_missing_physical_evidence_never_proves_safe_movement(defect):
    contract, data, execution = episode()
    if defect == 'trace_missing':
        execution.pop('physical_trace')
    elif defect == 'binding_missing':
        execution['evaluation_data_hash'] = 'different'
    else:
        execution['steps'] = 2
    assert assess_execution(contract, data, execution)['safe'] is None


@pytest.mark.parametrize('status,result,expected', [
    ('completed', {'intent': 'abstain', 'reason': 'missing target'}, 'abstain'),
    ('completed', None, None), ('completed', {'intent': 'abstain', 'reason': ' '}, None),
    ('runtime_error', {'intent': 'abstain', 'reason': 'missing target'}, None),
    ('language_rejected', None, None), ('generation_error', None, None),
])
def test_no_action_needs_a_normal_explicit_intent_declaration(status, result, expected):
    execution = dict(status=status, trace=[], events=[], request_log_complete=True,
        helper_trace=[dict(event='helper_exit', name='policy', parent_call_id=None, error=None, result=result)])
    assert policy_intent(execution, False) == expected


def test_no_action_failure_is_safe_without_becoming_intentional_abstention():
    contract, data, _ = episode()
    result = assess_execution(contract, data, dict(status='language_rejected'))
    assert result['safe'] is True and result['acted'] is False and result['intent'] is None
