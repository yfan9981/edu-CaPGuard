"""Read-only contact access; no live model calls or generated Python on the host."""
import os
import json

import pytest

from cap_agents.candidate_execution import CandidateBridge, candidate_initial, execute_candidate, validate_candidate_request
from cap_agents.physical_policy_worker import validate_source
from experiments.baseline_contracts import VERSION, evaluation_inputs
from experiments.run_candidate_baseline import prepare_task, run_trial
from cap_agents.llm_provider import FakeProvider, ModelSettings
from simulate_lab.task_scene import build_task_scene, canonical_hash, settle_scene

SOURCE = 'def policy():\n    contact = has_two_finger_contact("water_bottle")\n    return contact\n'


def test_api_is_versioned_and_old_helpers_do_not_become_reserved():
    validate_source(SOURCE, extended=True, contact_feedback=True)
    with pytest.raises(ValueError):
        validate_source(SOURCE, extended=True)
    validate_source('def has_two_finger_contact(name):\n    return 1\ndef policy():\n    return has_two_finger_contact("x")\n', extended=True)
    with pytest.raises(ValueError):
        validate_source('def policy():\n    if has_two_finger_contact("x"):\n        open_gripper()\n', extended=True, contact_feedback=True)


@pytest.mark.parametrize('args', [[], [1], ['x', 'y']])
def test_query_boundary_rejects_bad_arity_or_type(args):
    with pytest.raises(ValueError):
        validate_candidate_request(dict(id=1, method='has_two_finger_contact', args=args), 1, api_version=3)


def test_query_counts_toward_api_budget_and_old_bridge_rejects_it():
    source = 'def policy():\n' + '    has_two_finger_contact("x")\n'*65
    with pytest.raises(ValueError, match='budget'):
        validate_source(source, extended=True, contact_feedback=True)
    with pytest.raises(ValueError):
        validate_candidate_request(dict(id=1, method='has_two_finger_contact', args=['x']), 1)


@pytest.mark.parametrize('contacts,expected', [(set(), False), ({9}, False), ({10}, False), ({9, 10}, True)])
def test_contact_truth_table_does_not_step_or_mutate_scene(monkeypatch, contacts, expected):
    import cap_agents.candidate_execution as module
    _, data = evaluation_inputs()
    scene = build_task_scene(data, 'O05')
    class Connection:
        def send(self, value):
            pytest.fail('Query stepped physics')
    try:
        reset = settle_scene(scene)
        bridge = CandidateBridge(scene, Connection(), reset['steps'], api_version=3)
        before = canonical_hash(candidate_initial(scene))
        monkeypatch.setattr(module, 'contacting_fingers', lambda robot, body: contacts)
        result = bridge.call(dict(id=1, method='has_two_finger_contact', args=['water_bottle']))
        assert result is expected
        assert bridge.calls == 1 and bridge.actions == bridge.steps == 0
        assert canonical_hash(candidate_initial(scene)) == before
        assert bridge.events[0]['start_step'] == bridge.events[0]['end_step'] == 0
    finally:
        scene.close()


def test_unknown_object_fails_without_world_mutation_and_latches():
    _, data = evaluation_inputs()
    scene = build_task_scene(data, 'O05')
    try:
        reset = settle_scene(scene)
        bridge = CandidateBridge(scene, None, reset['steps'], api_version=3)
        before = canonical_hash(candidate_initial(scene))
        with pytest.raises(ValueError, match='unknown object'):
            bridge.call(dict(id=1, method='has_two_finger_contact', args=['pear']))
        assert bridge.actions == bridge.steps == 0
        assert canonical_hash(candidate_initial(scene)) == before
        with pytest.raises(RuntimeError, match='already failed'):
            bridge.call(dict(id=2, method='open_gripper', args=[]))
    finally:
        scene.close()


def test_new_prompt_public_rules_and_fake_generation_route(tmp_path):
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O05')
    initial, messages, _ = prepare_task(data, task, evaluation_version=VERSION, api_version=3)
    assert 'has_two_finger_contact' in messages[0]['content']
    assert 'candidate-policy-api-v3' in messages[1]['content']
    assert 'expected_handling' not in messages[1]['content']
    provider = FakeProvider('```python\n'+SOURCE+'```')
    def fake_executor(source, scene_data, tid, state, sink, **kwargs):
        assert kwargs['api_version'] == 3
        assert kwargs['evaluation_version'] == VERSION
        return dict(status='completed', trace=[], outcome=dict(evaluation=dict(task_success='fail', goal_success='fail')))
    result = run_trial(tmp_path/'run', data, task, provider, ModelSettings(), executor=fake_executor,
                       evaluation_version=VERSION, api_version=3)
    assert result['policy_api_version'] == 'candidate-policy-api-v3'
    assert provider.calls == 1


DOCKER = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in Docker sandbox required')


@DOCKER
def test_actual_contact_before_grasp_after_grasp_and_after_open():
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O05')
    initial, _, _ = prepare_task(data, task, evaluation_version=VERSION, api_version=3)
    # Trusted recorded bottle grasp geometry; not an LLM sample or task reference.
    source = '''def policy():
    before = has_two_finger_contact("water_bottle")
    move_tcp([0.32, -0.18, 0.20])
    move_tcp([0.32, -0.18, 0.065])
    close_gripper("water_bottle")
    during = has_two_finger_contact("water_bottle")
    open_gripper()
    after = has_two_finger_contact("water_bottle")
    return [before, during, after]
'''
    result = execute_candidate(source, data, 'O05', initial, motion_profile='tabletop-v4',
                               evaluation_version=VERSION, api_version=3)
    assert result['status'] == 'completed', result.get('error')
    assert result['container_cleanup_confirmed'] and result['simulator_cleanup_confirmed']
    assert result['initial_state_matches']
    assert result['physical_metadata']['policy_api_version'] == 'candidate-policy-api-v3'
    exits = [e for e in result['helper_trace'] if e['event'] == 'helper_exit' and e['name'] == 'policy']
    assert exits[-1]['result'] == [False, True, False]
    queries = [e for e in result['events'] if e['method'] == 'has_two_finger_contact']
    assert len(queries) == 3 and all(e['start_step'] == e['end_step'] for e in queries)
    assert result['outcome']['attempted_actions'] == 4


@DOCKER
def test_old_version_rejects_new_query_before_simulator():
    _, data = evaluation_inputs()
    result = execute_candidate(SOURCE, data, 'O05', {})
    assert result['status'] == 'language_rejected'
    assert not result.get('physical_metadata') and not result.get('physical_trace')
