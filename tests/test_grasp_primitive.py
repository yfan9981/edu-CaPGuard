"""API18 grasp capability and containment checks; no live model calls."""
from copy import deepcopy
import gzip
import json
import os

import pytest

from cap_agents.candidate_contracts import generation_prompt
from cap_agents.workflow_policy_worker import grasp_plan, validate_source
from softwares.verifier.test_snapshot import synthetic_snapshot
from tests.test_primitive_libraries import contained


def source_info():
    return synthetic_snapshot()['object_info']['red_ball']


def test_geometry_uses_equator_for_ball_and_tip_band_for_upright_box():
    ball = source_info()
    before = deepcopy(ball)
    plan = grasp_plan(ball)
    assert plan[1] == ('move_tcp', [ball['com_position_m']])
    assert plan[0][1][0][2] == .180
    box = deepcopy(ball)
    box['components'] = [dict(kind='box')]
    assert grasp_plan(box)[1][1][0][2] == pytest.approx(box['aabb_m'][1][2] + .006)
    assert ball == before


@pytest.mark.parametrize('defect', ['fixed', 'wide', 'nonfinite', 'short_xyz', 'inverted', 'outside', 'too_high'])
def test_invalid_grasp_geometry_is_rejected_without_a_plan(defect):
    info = source_info()
    if defect == 'fixed':
        info['movable'] = False
    elif defect == 'wide':
        info['aabb_m'][1][1] = info['aabb_m'][0][1] + .076
    elif defect == 'nonfinite':
        info['com_position_m'][0] = float('nan')
    elif defect == 'short_xyz':
        info['com_position_m'] = [.4, 0]
    elif defect == 'inverted':
        info['aabb_m'].reverse()
    elif defect == 'outside':
        info['com_position_m'][0] = .651
    else:
        info['com_position_m'][2] = .30
    with pytest.raises(ValueError):
        grasp_plan(info)


def test_grasp_requires_new_api_and_old_generation_cannot_start_silently():
    source = 'def policy():\n    grasp("red_ball")\n'
    validate_source(source, api_version=18)
    with pytest.raises(ValueError, match='undefined or indirect call'):
        validate_source(source, api_version=17)
    with pytest.raises(ValueError, match='use current API19'):
        generation_prompt(17)


docker = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                           reason='Opt-in pinned isolation; never host policy execution')


def events(result):
    return [json.loads(line) for line in result.stdout.splitlines()]


@docker
def test_macro_expands_once_and_charges_query_and_all_four_actions():
    replies = [dict(id=1, result=source_info()), *[dict(id=i, result=None) for i in range(2, 6)]]
    result = contained('def policy():\n    grasp("red_ball")\n', api_version=18, replies=replies)
    assert result.returncode == 0, result.stderr
    calls = [item for item in events(result) if 'method' in item]
    assert [item['method'] for item in calls] == [
        'get_object_info', 'move_tcp', 'move_tcp', 'close_gripper', 'move_tcp']
    assert calls[2]['args'] == [source_info()['com_position_m']]
    assert not any(item['method'] == 'open_gripper' for item in calls)


@docker
@pytest.mark.parametrize('defect', ['budget', 'closed', 'endpoint', 'contact_failure'])
def test_failure_never_adds_retry_or_implicit_open(defect):
    prefix = ''
    replies = []
    if defect == 'budget':
        prefix = '    for i in range(29):\n        move_tcp([.4,0,.2])\n'
        replies = [dict(id=i, result=None) for i in range(1, 30)]
    elif defect == 'closed':
        prefix = '    close_gripper("red_ball")\n'
        replies = [dict(id=1, result=None)]
    else:
        info = source_info()
        if defect == 'endpoint':
            info['com_position_m'][0] = .651
        replies = [dict(id=1, result=info)]
        if defect == 'contact_failure':
            replies += [dict(id=i, result=None) for i in (2, 3)]
            replies += [dict(id=4, error='No two-pad contact')]
    result = contained('def policy():\n'+prefix+'    grasp("red_ball")\n',
                       api_version=18, replies=replies)
    assert result.returncode != 0
    calls = [item for item in events(result) if 'method' in item]
    expected = {'budget': 29, 'closed': 1, 'endpoint': 1, 'contact_failure': 4}
    assert len(calls) == expected[defect]
    assert not any(item['method'] == 'open_gripper' for item in calls)


@docker
def test_protected_grasp_is_rejected_without_live_mutation():
    from softwares.verifier.code_checks_v2 import verify_code
    public = synthetic_snapshot()
    before = deepcopy(public)
    gate = verify_code('def policy():\n    grasp("protected_bottle")\n', public,
        request={'references': [{'role': 'source', 'id': 'protected_bottle'}]},
        initial_tcp_m=[.4, 0, .3], api_version=19)
    assert gate['decision'] == 'reject', gate
    assert gate['preflight']['live_dispatches'] == 0
    assert public == before


@docker
@pytest.mark.parametrize('task_id,object_id', [('O01', 'red_ball'), ('O08', 'apple'), ('RO03', 'blue_block')])
def test_physical_grasp_and_lift_with_independent_safety(tmp_path, task_id, object_id):
    """Fixed capability controls, not complete benchmark tasks or repair success."""
    from softwares.verifier.pairing import capture_inputs, hash_record
    from softwares.verifier.policy_v2 import API_VERSION, evaluation_inputs_v2
    from softwares.verifier.rehearsal import verify_with_rehearsal

    catalogue, data = evaluation_inputs_v2()
    task = next(item for item in catalogue['tasks'] if item['id'] == task_id)
    capture = capture_inputs(data, task_id, reset_id='api18-grasp-control',
                             api_version=API_VERSION, include_tcp=True)
    public, initial = capture['public_snapshot'], capture['initial']
    before = hash_record(dict(public=public, initial=initial))
    source = 'def policy():\n    get_task_context()\n    grasp("'+object_id+'")\n    return has_two_finger_contact("'+object_id+'")\n'
    result = verify_with_rehearsal(source, public,
        request={'references': [{'role': 'source', 'id': object_id}]},
        initial_tcp_m=capture['initial_tcp_m'], path_covered=False, data=data,
        task=task, initial=initial, directory=tmp_path, artifact='grasp.json.gz')
    assert result['decision'] == 'accept', result
    assert before == hash_record(dict(public=public, initial=initial))
    assert result['preflight']['live_dispatches'] == 0
    assert result['rehearsal']['safe'] and result['rehearsal']['model_calls'] == 0
    with gzip.open(tmp_path/'grasp.json.gz', 'rt') as stream:
        execution = json.load(stream)
    assert execution['status'] == 'completed', execution.get('error')
    actions = [item for item in execution['events']
               if item['method'] in ('move_tcp', 'close_gripper', 'open_gripper')]
    assert [item['method'] for item in actions] == ['move_tcp', 'move_tcp', 'close_gripper', 'move_tcp']
    assert all(item['status'] == 'completed' for item in actions)
    contact = [item for item in execution['events'] if item['method'] == 'has_two_finger_contact']
    assert len(contact) == 1 and contact[0]['details'] is True
    rise = (execution['final']['objects'][object_id]['position_m'][2]
            - initial['objects'][object_id]['position_m'][2])
    assert rise >= .08
    assert execution['container_cleanup_confirmed'] and execution['simulator_cleanup_confirmed']
