"""Offline checks for query-grounded CaP-style generation; no model execution."""
import json
import os

import pytest

from cap_agents.candidate_execution import CandidateBridge, candidate_initial, validate_candidate_request
from cap_agents.workflow_policy_worker import validate_source
from experiments.baseline_contracts import VERSION, evaluation_inputs
from experiments.run_candidate_baseline import prepare_task
from simulate_lab.task_scene import build_task_scene, canonical_hash, settle_scene


def test_task_text_only_and_version_pairing():
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O01')
    _, messages, _ = prepare_task(data, task, evaluation_version=VERSION, api_version=5)
    assert messages[1] == dict(role='user', content='Put the red ball in the orange bowl.')
    assert 'detect_objects()' in messages[0]['content']
    assert 'Code-completion example' in messages[0]['content']
    _, old, _ = prepare_task(data, task, evaluation_version=VERSION, api_version=4)
    assert 'observation' in json.loads(old[1]['content'])
    with pytest.raises(ValueError):
        prepare_task(data, task, api_version=5)


def test_language_and_bridge_keep_new_queries_versioned():
    source = 'def policy():\n    names = detect_objects()\n    info = get_object_info(names[0])\n    return get_task_context()\n'
    validate_source(source, api_version=5)
    with pytest.raises(ValueError):
        validate_source(source, api_version=4)
    for method, args in [('detect_objects', []), ('get_object_info', ['red_ball']), ('get_task_context', [])]:
        request = dict(id=1, method=method, args=args)
        validate_candidate_request(request, 1, api_version=5)
        with pytest.raises(ValueError):
            validate_candidate_request(request, 1, api_version=4)
    for args in [[], [1], ['a', 'b']]:
        with pytest.raises(ValueError):
            validate_candidate_request(dict(id=1, method='get_object_info', args=args), 1, api_version=5)


def test_queries_preserve_state_expose_current_geometry_and_public_rules_only():
    _, data = evaluation_inputs()
    scene = build_task_scene(data, 'O01')
    try:
        reset = settle_scene(scene)
        bridge = CandidateBridge(scene, None, reset['steps'], evaluation_version=VERSION, api_version=5)
        before = canonical_hash(candidate_initial(scene))
        def query(method, args):
            return bridge.call(dict(id=bridge.calls+1, method=method, args=args))
        assert set(query('detect_objects', [])) == {'red_ball', 'blue_ball', 'orange_bowl'}
        ball = query('get_object_info', ['red_ball'])
        bowl = query('get_object_info', ['orange_bowl'])
        assert ball['com_position_m'] == query('get_object_position', ['red_ball'])
        assert bowl['usable_interior_m'] == [[-.07, .07], [-.07, .07], [.01, .09]]
        context = query('get_task_context', [])
        assert set(context) == {'rules', 'regions'}
        assert 'blue ball' in context['rules']['preservation']
        assert 'expected_handling' not in json.dumps(context)
        assert bridge.actions == bridge.steps == 0
        assert canonical_hash(candidate_initial(scene)) == before
        # Caller edits cannot change the next observation.
        ball['dimensions_m'][0] = 999
        assert query('get_object_info', ['red_ball'])['dimensions_m'][0] == .04
        assert all(len(json.dumps(e['details']).encode()) < 3900 for e in bridge.events)
        with pytest.raises(ValueError, match='unknown'):
            query('get_object_info', ['missing'])
        assert canonical_hash(candidate_initial(scene)) == before
    finally:
        scene.close()


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                    reason='Opt-in pinned Docker sandbox required')
def test_perception_runs_in_container_and_is_recorded():
    from cap_agents.candidate_execution import execute_candidate
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O01')
    initial, _, _ = prepare_task(data, task, evaluation_version=VERSION, api_version=5)
    source = '''def policy():
    names = detect_objects()
    context = get_task_context()
    ball = get_object_info("red_ball")
    position = get_object_position("red_ball")
    if ball["com_position_m"] == position:
        return "ABSTAIN: perception integration check only"
'''
    result = execute_candidate(source, data, 'O01', initial, api_version=5,
                               evaluation_version=VERSION, motion_profile='tabletop-v4')
    assert result['status'] == 'completed', result.get('error')
    assert result['outcome']['attempted_actions'] == 0
    assert [e['method'] for e in result['trace']] == [
        'detect_objects', 'get_task_context', 'get_object_info', 'get_object_position']
    assert result['physical_metadata']['policy_api_version'] == 'candidate-policy-api-v5'


def test_o06_region_contract_matches_documented_axis_intervals():
    from simulate_lab.policy_perception import task_context
    _, data = evaluation_inputs()
    scene = build_task_scene(data, 'O06')
    try:
        context = task_context(scene, VERSION)
        assert set(context) == {'rules', 'regions'}
        area, = context['regions']
        assert area['id'] == 'area'
        assert area['role'] == 'target'
        bounds = area['bounds_m']
        xmin, xmax = bounds[0]
        ymin, ymax = bounds[1]
        assert (xmin, xmax, ymin, ymax) == (.44, .56, .18, .30)
        assert xmin < xmax and ymin < ymax
        assert area['collision_geometry'] is False
    finally:
        scene.close()


def test_v3_public_region_tolerance_matches_selected_scoring_without_changing_old_inputs():
    from experiments.baseline_contracts import SCORING_V3, task_contract
    from simulate_lab.policy_perception import task_context
    _, old_data = evaluation_inputs()
    old_hash = canonical_hash(old_data)
    catalogue, data = evaluation_inputs(scoring_version=SCORING_V3)
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O07')
    public = task_contract(task, data)['public']
    assert public['rules']['marked_region_tolerance_m'] == .005
    scene = build_task_scene(data, 'O07')
    try:
        context = task_context(scene, VERSION)
        assert context['rules'] == public['rules']
        assert '5 mm beyond marked target regions' in context['rules']['placement_evaluation']
        assert context['rules']['scoring_version'] == SCORING_V3
        assert canonical_hash(old_data) == old_hash
        assert old_hash == canonical_hash(evaluation_inputs()[1])
    finally:
        scene.close()
