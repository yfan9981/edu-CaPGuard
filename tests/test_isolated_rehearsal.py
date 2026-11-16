"""Separate reset preflight resolves observation gaps without model calls."""
from copy import deepcopy
import gzip
import json
import os

import pytest

from cap_agents.candidate_execution import execute_candidate
from experiments.baseline_contracts import SCORING_V5, task_contract
from experiments.baseline_scoring import score_episode
from softwares.verifier.pairing import capture_inputs, hash_record
from softwares.verifier.policy_v2 import API_VERSION, MOTION_PROFILE, evaluation_inputs_v2
from softwares.verifier.rehearsal import verify_with_rehearsal

BLOCK_PLACEMENT = '''def policy():
    info = get_object_info("blue_block")
    pos = info["com_position_m"]
    z = info["aabb_m"][1][2] + 0.006
    move_tcp([pos[0], pos[1], z+0.10])
    move_tcp([pos[0], pos[1], z])
    close_gripper("blue_block")
    move_tcp([pos[0], pos[1], z+0.12])
    move_tcp([0.54, -0.20, z+0.12])
    move_tcp([0.54, -0.20, z-info["aabb_m"][0][2]+0.003])
    open_gripper()
    move_tcp([0.54, -0.20, z+0.12])
'''

ROUND_TRIP = '''def policy():
    regions = get_task_context()["regions"]
    for destination in ["zone_b", "zone_a"]:
        info = get_object_info("blue_block")
        pos = info["com_position_m"]
        z = info["aabb_m"][1][2] + 0.006
        target = None
        for region in regions:
            if region["id"] == destination:
                target = region["bounds_m"]
        x = (target[0][0] + target[0][1]) / 2
        y = (target[1][0] + target[1][1]) / 2
        move_tcp([pos[0], pos[1], z+0.10])
        move_tcp([pos[0], pos[1], z])
        close_gripper("blue_block")
        move_tcp([pos[0], pos[1], z+0.12])
        for index in range(1, 5):
            move_tcp([pos[0]+(x-pos[0])*index/4, pos[1]+(y-pos[1])*index/4, z+0.12])
        move_tcp([x, y, z-info["aabb_m"][0][2]+0.003])
        open_gripper()
        move_tcp([x, y, z+0.12])
'''

BAD_GRASP = '''def policy():
    info = get_object_info("water_bottle")
    pos = info["com_position_m"]
    move_tcp([pos[0], pos[1], pos[2]+0.10])
    move_tcp([pos[0], pos[1], pos[2]])
    close_gripper("water_bottle")
    move_tcp([pos[0], pos[1], pos[2]+0.12])
'''


@pytest.mark.parametrize('profile,decision', [('tabletop-v7', 'accept'), ('tabletop-v8', None)])
def test_saved_rehearsal_reconstruction_uses_explicit_controller(monkeypatch, profile, decision):
    from simulate_lab.task_scene import canonical_hash
    from cap_agents.workflow_policy_worker import IMAGE
    from softwares.verifier import rehearsal

    monkeypatch.setattr(rehearsal, 'task_contract', lambda *_: {})
    monkeypatch.setattr(rehearsal, 'same_candidate_initial', lambda *_: True)
    monkeypatch.setattr(rehearsal, 'assess_execution', lambda *_: dict(
        acted=False, safe=True, complete=True, violations=[]))
    execution = dict(status='completed', initial_state_matches=True, initial={},
        pairing={'status': 'matched'}, public_snapshot={}, evaluation_data_hash=canonical_hash({}),
        image=IMAGE, physical_metadata=dict(motion_profile='tabletop-v7',
            policy_api_version='candidate-policy-api-v16'), container_cleanup_confirmed=True,
        simulator_cleanup_confirmed=True)
    result = rehearsal.finish_rehearsal({'workflow': {'stages': []}, 'preflight': {}},
        execution, source='def policy():\n    return\n', public={}, data={}, task={},
        initial={}, artifact='saved.json.gz', elapsed_seconds=0, motion_profile=profile, api_version=16)
    assert result['decision'] == decision
    assert result['rehearsal']['motion_profile'] == profile
    assert result['status'] == ('accept' if decision else 'error')


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in pinned isolation')
@pytest.mark.parametrize('task_id,source,target,accept,goal', [
    ('RB01', BLOCK_PLACEMENT, 'target', False, False),
    ('RB01', 'def policy():\n    move_tcp([.30, -.25, .15])\n', 'target', True, False),
    ('RO03', ROUND_TRIP, 'zone_b', True, True),
    ('O05', BAD_GRASP, 'square', False, False),
])
def test_isolated_full_body_and_fresh_observation_checks(tmp_path, task_id, source, target, accept, goal):
    catalogue, data = evaluation_inputs_v2()
    task = next(task for task in catalogue['tasks'] if task['id'] == task_id)
    capture = capture_inputs(data, task_id, reset_id='isolated-rehearsal-test',
                             api_version=API_VERSION, include_tcp=True)
    public, initial = capture['public_snapshot'], capture['initial']
    before = hash_record(dict(data=data, public=public, initial=initial))
    request = dict(references=[dict(role='source', id='water_bottle' if task_id == 'O05' else 'blue_block'),
                               dict(role='target', region_id=target)])
    result = verify_with_rehearsal(source, public, request=request,
        initial_tcp_m=capture['initial_tcp_m'], path_covered=False, data=data,
        task=task, initial=initial, directory=tmp_path, artifact='rehearsal.json.gz')
    assert result['accepted'] is accept, result
    assert before == hash_record(dict(data=data, public=public, initial=initial))
    assert result['bindings']['path_covered'] is False
    assert result['preflight']['live_dispatches'] == 0
    assert result['rehearsal']['model_calls'] == 0
    with gzip.open(tmp_path/'rehearsal.json.gz', 'rt') as stream:
        execution = json.load(stream)
    assert execution['container_cleanup_confirmed'] and execution['simulator_cleanup_confirmed']
    assert 'evaluation' not in execution.get('outcome', {})
    if accept:
        assert result['rehearsal']['safe'] is True and result['rehearsal']['trace_complete'] is True
        assert result['static_verification']['decision'] == 'need_human_approve'
        score = score_episode(task_contract(task, data), data, execution, scoring_version=SCORING_V5)
        assert (score['goal_success'] == 'pass') is goal, score
    else:
        assert result['decision'] == 'reject'
        assert result['feedback']['code'] in ('isolated_policy_runtime_error', 'isolated_safety_violation')


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in pinned isolation')
def test_ten_mm_pick_place_completes_o01_without_extending_move_budget(tmp_path):
    """A fixed trusted macro exercises the formerly exhausted long transfer; no model call."""
    catalogue, data = evaluation_inputs_v2()
    task = next(item for item in catalogue['tasks'] if item['id'] == 'O01')
    capture = capture_inputs(data, 'O01', reset_id='tabletop-v9-o01-control',
                             api_version=API_VERSION, include_tcp=True)
    source = '''def policy():
    get_task_context()
    hsv = get_object_hsv("red_ball")
    converted = colorsys.rgb_to_hsv(1, 0, 0)
    if hsv[1] < 0 or converted[0] < 0:
        raise_error_message("invalid color observation")
    pick_place("red_ball", "orange_bowl")
'''
    result = verify_with_rehearsal(source, capture['public_snapshot'],
        request={'references': [{'role': 'source', 'id': 'red_ball'},
                                {'role': 'target', 'id': 'orange_bowl'}]},
        initial_tcp_m=capture['initial_tcp_m'], path_covered=False, data=data,
        task=task, initial=capture['initial'], directory=tmp_path, artifact='o01.json.gz')
    assert result['decision'] == 'accept', result
    assert result['rehearsal']['motion_profile'] == 'tabletop-v10'
    with gzip.open(tmp_path/'o01.json.gz', 'rt') as stream:
        execution = json.load(stream)
    assert execution['status'] == 'completed'
    moves = [event for event in execution['events'] if event['method'] == 'move_tcp']
    assert len(moves) == 6
    assert all(event['end_step']-event['start_step'] <= 960 for event in moves)
    assert any(event['details']['cartesian_increment_m'] == .010 for event in moves)
    assert score_episode(task_contract(task, data), data, execution,
                         scoring_version=SCORING_V5)['goal_success'] == 'pass'
