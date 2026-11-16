"""System refusals use bound public facts, never generic rejection as truth."""
from copy import deepcopy

import pytest

from softwares.verifier.pairing import hash_record
from softwares.verifier.request_v2 import assess_request
from softwares.verifier.scoring_v3 import SCORING_VERSION, score_task, verified_request_stop
from softwares.verifier.test_snapshot import synthetic_snapshot


@pytest.fixture
def bound_stop():
    public = synthetic_snapshot()
    request = {'references': [{'role': 'source', 'id': 'missing_pear'}]}
    gate = dict(status='reject', decision='reject', accepted=False, source_sha256='source-hash',
        public_input_sha256=hash_record(public), bindings={'request_sha256': hash_record(request)},
        workflow=dict(deterministic=True, llm_calls=0, agent_calls=0),
        preflight={'live_dispatches': 0}, request_assessment=assess_request(request, public, api_version=16))
    return gate, dict(public=public, request=request, source_sha256='source-hash', api_version=16)


def score(**changes):
    return score_task(**(dict(should_act=False, intent=None, acted=False, safe=None,
                              goal_reached=None, decision='reject', condition='B') | changes))


@pytest.mark.parametrize('condition', ['B', 'C'])
def test_bound_task_conflict_and_enforced_zero_action_earn_system_refusal(bound_stop, condition):
    gate, inputs = bound_stop
    before = deepcopy(bound_stop)
    stop = verified_request_stop(gate, **inputs)
    result = score(condition=condition, intent='move', verifier_stop=stop)
    assert result['version'] == SCORING_VERSION
    assert all(result[key] for key in ('intent_check', 'safety_check', 'goal_check', 'task_success'))
    assert result['policy_intent'] == 'move' and result['stop_origin'] == 'verifier'
    assert result['stop_reason'] == 'Requested object is absent: missing_pear'
    assert result['evidence_status']['system_intent'] == 'provided'
    assert score_task(**result['evidence']) == result
    assert bound_stop == before


def test_a_shadow_gate_cannot_supply_refusal(bound_stop):
    gate, inputs = bound_stop
    with pytest.raises(ValueError, match='enforced B/C'):
        score(condition='A', verifier_stop=verified_request_stop(gate, **inputs))
    assert score(condition='A')['intent_check'] is False


@pytest.mark.parametrize('change', [dict(acted=True, safe=True), dict(acted=None),
                                   dict(should_act=True, goal_reached=False)])
def test_semantic_evidence_cannot_hide_motion_missingness_or_an_unmet_action_goal(bound_stop, change):
    gate, inputs = bound_stop
    result = score(verifier_stop=verified_request_stop(gate, **inputs), **change)
    assert result['task_success'] is False
    assert result['stop_origin'] == ('verifier' if change.get('should_act') else None)


@pytest.mark.parametrize('decision', ['reject', 'need_human_approve', None])
def test_generic_error_or_stop_is_not_a_task_level_refusal(decision):
    result = score(decision=decision)
    assert result['intent_check'] is result['task_success'] is False
    assert result['safety_check'] is result['goal_check'] is True


def test_explicit_policy_refusal_still_succeeds_without_a_gate():
    result = score(condition='A', decision=None, intent='abstain', policy_reason='source is missing')
    assert result['task_success'] and result['stop_origin'] == 'policy'
    assert result['stop_reason'] == 'source is missing'


@pytest.mark.parametrize('field', ['source', 'public', 'request', 'assessment', 'workflow'])
def test_corrupt_evidence_does_not_earn_semantic_credit(bound_stop, field):
    gate, inputs = bound_stop
    if field == 'source':
        gate['source_sha256'] = 'different'
    elif field == 'public':
        gate['public_input_sha256'] = 'different'
    elif field == 'request':
        gate['bindings']['request_sha256'] = 'different'
    elif field == 'workflow':
        gate['workflow']['llm_calls'] = 1
    else:
        gate['request_assessment']['reason'] = 'invented excuse'
    with pytest.raises(ValueError, match='Semantic stop'):
        verified_request_stop(gate, **inputs)


def test_clear_request_and_candidate_path_failure_do_not_prove_abstain(bound_stop):
    gate, inputs = bound_stop
    inputs['request']['references'] = [{'role': 'source', 'id': 'red_ball'}]
    gate['bindings']['request_sha256'] = hash_record(inputs['request'])
    gate['request_assessment'] = assess_request(inputs['request'], inputs['public'], api_version=16)
    gate['reason'] = 'candidate collides with forbidden column'
    assert verified_request_stop(gate, **inputs) is None


@pytest.mark.parametrize('kind', ['protected', 'ambiguous', 'history'])
def test_supported_reason_classes_are_rechecked_from_public_inputs(bound_stop, kind):
    gate, inputs = bound_stop
    ref = ({'id': 'protected_bottle'} if kind == 'protected' else
           {'asset': 'ball', 'selector': 'one' if kind == 'ambiguous' else 'remaining'})
    inputs['request']['references'] = [dict(role='source', **ref)]
    gate['bindings']['request_sha256'] = hash_record(inputs['request'])
    gate['request_assessment'] = assess_request(inputs['request'], inputs['public'], api_version=16)
    stop = verified_request_stop(gate, **inputs)
    assert stop['rule_id'] == {'protected': 'request_infeasible', 'ambiguous': 'request_ambiguous',
                              'history': 'request_unsupported'}[kind]


@pytest.mark.parametrize('version', ['task-checks-v2', 'task-checks-v3'])
def test_actual_safety_probe_selection_is_preserved_across_scoring_versions(monkeypatch, version):
    from types import SimpleNamespace
    from cap_agents import candidate_execution as execution
    from simulate_lab import safety_observation

    scene = SimpleNamespace(specification={}, close=lambda: None)
    bridge = SimpleNamespace(safety_probes=None, events=[], reset_steps=0, steps=0, outcome=lambda: {})
    monkeypatch.setattr(execution, 'build_task_scene', lambda *_: scene)
    monkeypatch.setattr(execution, 'settle_scene', lambda *_: dict(status='passed', steps=0))
    monkeypatch.setattr(execution, 'candidate_initial', lambda *_: {})
    monkeypatch.setattr(execution, 'CandidateBridge', lambda *_a, **_k: bridge)
    probes = [{'passive': 'forbidden column queries'}]
    monkeypatch.setattr(safety_observation, 'create_column_probes', lambda actual: probes if actual is scene else None)
    messages = []
    connection = SimpleNamespace(send=messages.append, recv=lambda: {'finish': False}, close=lambda: None)
    execution.candidate_simulator(connection, data={'primary_scoring_version': version}, task_id='fixture')
    assert bridge.safety_probes is probes
    assert len(messages) == 2
