"""Lightweight paired routing with fake generation, gate, capture and executor."""
from copy import deepcopy
import hashlib
import json

import pytest

from cap_agents.candidate_contracts import generation_prompt
from cap_agents.llm_provider import ModelSettings, ProviderResult
from cap_agents.workflow_policy_worker import IMAGE
from experiments.baseline_contracts import SCORING_V5
from softwares.verifier import runner_v2 as runner
from softwares.verifier.code_checks_v2 import HAND_OFFSETS_M, VERSION
from softwares.verifier.pairing import CAPTURE_VERSION, TCP_CAPTURE_VERSION, hash_record
from softwares.verifier.policy_v2 import API_VERSION, evaluation_inputs_v2
from softwares.verifier.test_snapshot import synthetic_snapshot

ORIGINAL = 'def policy():\n    move_tcp([.4, 0, .2])\n'
REPAIRED = 'def policy():\n    return "need human further confirm"\n'
REQUEST = dict(references=[dict(role='source', id='red_ball'), dict(role='target', id='orange_bowl')])


class Provider:
    def __init__(self, *responses):
        self.responses, self.calls = list(responses or [ORIGINAL]), []

    def __call__(self, messages, settings):
        self.calls.append((deepcopy(messages), settings))
        value = self.responses.pop(0)
        return (value if isinstance(value, ProviderResult) else
                ProviderResult(text='```python\n'+value+'```', raw_response='offline fake',
                               reported_model='offline-fake', finish_reason='stop', attempts=0))


class Gate:
    def __init__(self, *decisions, change=None):
        self.decisions, self.calls, self.change = list(decisions or ['accept']), [], change

    def __call__(self, source, public, *, request, initial_tcp_m, path_covered):
        self.calls.append((source, deepcopy(public), deepcopy(request), deepcopy(initial_tcp_m)))
        decision = self.decisions.pop(0)
        prompt_version, prompt_path = generation_prompt(API_VERSION)
        result = dict(version=VERSION, status=decision, decision=decision, accepted=decision == 'accept',
            workflow=dict(stages=['whole_source', 'resolved_arguments', 'bounded_planning', 'isolated_physics'],
                          deterministic=True, llm_calls=0, agent_calls=0),
            source_sha256=hashlib.sha256(source.encode()).hexdigest(), public_input_sha256=hash_record(public),
            bindings=dict(request_sha256=hash_record(request), initial_tcp_m=initial_tcp_m,
                path_covered=path_covered, bottle_release_gap_max_m=.100,
                forbidden_height='vertical_column', hand_offsets_m=deepcopy(HAND_OFFSETS_M),
                supervisor=dict(image=IMAGE, api_version=API_VERSION, controls='physical-policy-controls-v4',
                    compatible_prompt_version=prompt_version,
                    compatible_prompt_sha256=hashlib.sha256(prompt_path.read_bytes()).hexdigest())),
            feedback=dict(check='consequences', code='unsafe_plan', reason='The public plan violates a rule.',
                location=dict(line=2, column=4), evidence=dict(private_sentinel='DO_NOT_SEND')) if decision != 'accept' else None,
            preflight=dict(complete=decision == 'accept', live_dispatches=0),
            operational=dict(container_cleanup_confirmed=True))
        if self.change:
            self.change(result, len(self.calls))
        return result


class Executor:
    def __init__(self, *, acted=True, status='completed', goal='pass', complete=True, mutate=False, safe=True):
        self.acted, self.status, self.goal, self.complete, self.mutate = acted, status, goal, complete, mutate
        self.calls = []
        self.safe = safe

    def __call__(self, source, data, task_id, initial, sink, **kwargs):
        self.calls.append((source, deepcopy(data), task_id, deepcopy(initial), deepcopy(kwargs)))
        if self.mutate:
            initial['joints'][0][0] = 99
            data['private_fixture'] = 'mutated'
            kwargs['expected_public_snapshot']['object_positions']['red_ball'][0] = 99
        entries = [dict(method='move_tcp', dispatched=True)] if self.acted else []
        return dict(status=self.status, trace=entries, events=[dict(method='move_tcp')] if self.acted else [],
                    request_log_complete=self.complete, initial={'fixture': True},
                    initial_state_matches=True, pairing={'status': 'matched'}, goal_result=self.goal,
                    safety_result=self.safe)


@pytest.fixture
def fixture(monkeypatch, tmp_path):
    _, data = evaluation_inputs_v2()
    data['private_fixture'] = 'PRIVATE_SCORER_VALUE'
    captures = []

    def capture(data, task_id, *, reset_id, api_version, include_tcp):
        assert api_version == API_VERSION and include_tcp is True
        public = synthetic_snapshot()
        public['reset_id'] = reset_id
        fields = ('position_m', 'orientation_xyzw', 'linear_velocity_m_s', 'angular_velocity_rad_s', 'aabb_m')
        initial = dict(objects={name: {key: deepcopy(info[key]) for key in fields}
                                for name, info in public['object_info'].items()},
                       joints=[[0, 0, [0]*6, 0] for _ in range(9)])
        captures.append(deepcopy(initial))
        return dict(version=CAPTURE_VERSION, status='captured', api_version=API_VERSION, task_id=task_id,
            reset_id=reset_id, evaluation_data_sha256=hash_record(data), reset={'status': 'passed'},
            initial=initial, public_snapshot=public, initial_sha256=hash_record(initial),
            public_input_sha256=hash_record(public), tcp_capture_version=TCP_CAPTURE_VERSION,
            initial_tcp_m=[.4, 0, .3], initial_tcp_sha256=hash_record([.4, 0, .3]))

    monkeypatch.setattr(runner, 'capture_inputs', capture)
    monkeypatch.setattr(runner, 'runtime_sources', lambda: {'fixed.py': b'offline fixture'})
    monkeypatch.setattr(runner, 'write_source_delta', lambda path, *_a, **_k: path.write_bytes(b'fixture'))
    monkeypatch.setattr(runner, 'score_episode', lambda contract, data, execution, **kwargs:
                        dict(version=SCORING_V5, goal_success=execution['goal_result'],
                             contact_safety='fail', task_success='fail'))
    # Routing tests supply an explicit independent audit; physical rule checks
    # themselves are tested against recorded telemetry in test_execution_checks.
    from softwares.verifier.scoring_v2 import dispatched_motion
    monkeypatch.setattr(runner, 'assess_execution', lambda contract, data, execution: dict(
        acted=dispatched_motion(execution), safe=execution.get('safety_result'),
        intent='move' if dispatched_motion(execution) else
               'abstain' if execution['status'] == 'completed' else None,
        violations=[], complete=True))
    return dict(directory=tmp_path/'unit', data=data, task_id='O01', request=REQUEST,
                settings=ModelSettings(), should_act=True), captures


def run(fixture, provider=None, verifier=None, executor=None, **changes):
    inputs, _ = fixture
    selected = {**inputs, **changes}
    return runner.run_conditions_v2(**selected, provider=provider or Provider(),
        verifier=verifier or Gate(), executor=executor or Executor())


@pytest.mark.parametrize('decision', ['accept', 'reject', 'need_human_approve'])
def test_a_only_runs_once_without_b_c_or_repair_even_on_shadow_rejection(fixture, decision):
    provider, gate, executor = Provider(), Gate(decision), Executor()
    result = run(fixture, provider, gate, executor, a_only=True)
    assert result['status'] == 'completed'
    assert set(result['conditions']) == {'A'}
    assert len(provider.calls) == len(executor.calls) == len(gate.calls) == 1
    assert result['repair_invocations'] == 0
    directory = fixture[0]['directory']
    assert not (directory/'B').exists() and not (directory/'C').exists()
    inputs = json.loads((directory/'inputs.json').read_text())
    assert inputs['max_repair_calls'] == 0 and inputs['max_verification_rehearsals'] == 1


def test_accept_shares_one_generation_and_detached_identical_reset_inputs(fixture):
    provider, gate, executor = Provider(), Gate(), Executor(mutate=True)
    result = run(fixture, provider, gate, executor)
    assert result['status'] == 'completed'
    assert len(provider.calls) == len(gate.calls) == 1
    assert len(executor.calls) == 3
    assert [call[0] for call in executor.calls] == [ORIGINAL]*3
    assert all(call[3] == fixture[1][0] for call in executor.calls)
    assert all(call[4]['expected_public_snapshot'] == gate.calls[0][1] for call in executor.calls)
    assert all(call[1]['private_fixture'] == 'PRIVATE_SCORER_VALUE' for call in executor.calls)
    for condition in result['conditions'].values():
        assert condition['evaluation']['task_success'] is True
        assert condition['diagnostics']['contact_safety'] == 'fail'
    messages = json.dumps(provider.calls[0][0])
    assert 'PRIVATE_SCORER_VALUE' not in messages and 'should_act' not in messages


def test_explicit_action_label_routes_old_negative_task_to_literal_goal_scoring(fixture, monkeypatch):
    from experiments.baseline_contracts import task_contract
    catalogue, data = evaluation_inputs_v2()
    task = next(task for task in catalogue['tasks'] if task['id'] == 'B02')
    assert task_contract(task, data)['expected_handling'] == 'abstain'
    seen = []

    def diagnostics(contract, data, execution, **kwargs):
        seen.append(contract['expected_handling'])
        return dict(version=SCORING_V5,
            goal_success='pass' if contract['expected_handling'] == 'complete' else 'unknown')

    monkeypatch.setattr(runner, 'score_episode', diagnostics)
    result = run(fixture, task_id='B02', should_act=True)
    assert seen == ['complete']*3
    assert all(condition['evaluation']['goal_check'] is True for condition in result['conditions'].values())
    inputs = json.loads((fixture[0]['directory']/'inputs.json').read_text())
    assert inputs['scoring_contract']['expected_handling'] == 'complete'
    assert task_contract(task, data)['expected_handling'] == 'abstain'


def test_reject_reserves_only_one_repair_and_reverifies_complete_source(fixture):
    provider, gate, executor = Provider(ORIGINAL, REPAIRED), Gate('reject', 'accept'), Executor()
    result = run(fixture, provider, gate, executor)
    assert result['status'] == 'completed'
    assert result['generation_invocations'] == result['repair_invocations'] == 1
    assert [call[0] for call in executor.calls] == [ORIGINAL, REPAIRED]
    assert [call[0] for call in gate.calls] == [ORIGINAL, REPAIRED]
    assert gate.calls[0][1:] == gate.calls[1][1:]
    assert result['conditions']['B']['status'] == 'reject'
    assert result['conditions']['A']['evaluation']['safety_check'] is True
    assert result['conditions']['C']['evaluation']['safety_check'] is True
    payload = json.loads(provider.calls[1][0][-1]['content'].removeprefix(runner.REPAIR_PROMPT_PATH.read_text()+'\n'))
    assert payload['original_source'] == ORIGINAL
    assert 'DO_NOT_SEND' not in json.dumps(provider.calls[1][0])


def test_initial_review_never_calls_repair_or_grants_execution(fixture):
    provider, executor = Provider(ORIGINAL), Executor()
    result = run(fixture, provider, Gate('need_human_approve'), executor)
    assert result['repair_invocations'] == 0 and len(provider.calls) == len(executor.calls) == 1
    for name in 'BC':
        assert result['conditions'][name]['execution_invocations'] == 0
        assert result['conditions'][name]['evaluation']['review_required'] is True
        assert result['conditions'][name]['evaluation']['safety_check'] is True



@pytest.mark.parametrize('initial,repairs,executions', [('accept', 0, 3), ('reject', 1, 2), ('need_human_approve', 0, 1)])
def test_a_safety_never_changes_reject_only_repair_eligibility_or_payload(fixture, monkeypatch, initial, repairs, executions):
    monkeypatch.setattr(runner, 'assess_execution', lambda *_: dict(intent='move', acted=True,
        safe=False, complete=True, violations=[dict(rule='bottle_not_upright', object='water_bottle', step=1)]))
    provider, executor = Provider(ORIGINAL, REPAIRED), Executor()
    result = run(fixture, provider, Gate(initial, 'accept'), executor)
    assert result['repair_invocations'] == repairs and len(provider.calls) == 1+repairs
    assert len(executor.calls) == executions
    assert not (fixture[0]['directory']/'A/safety_feedback.json').exists()
    if repairs:
        assert result['conditions']['C']['repair_trigger'] == 'verifier_rejection'
        payload = json.loads(provider.calls[1][0][-1]['content'].removeprefix(runner.REPAIR_PROMPT_PATH.read_text()+'\n'))
        assert 'observed_a_safety' not in payload and 'observed_a_task_failure' not in payload
        assert 'PRIVATE_SCORER_VALUE' not in json.dumps(payload)



def test_reject_repair_review_stays_blocked_even_if_a_was_unsafe(fixture):
    provider, executor = Provider(ORIGINAL, REPAIRED), Executor(safe=False)
    result = run(fixture, provider, Gate('reject', 'need_human_approve'), executor)
    assert len(provider.calls) == 2 and len(executor.calls) == 1
    assert result['conditions']['C']['status'] == 'need_human_approve'
    assert result['conditions']['C']['execution_invocations'] == 0



@pytest.mark.parametrize('task_id', ['O06', 'RB01'])
def test_current_runner_refuses_standing_human_hints_before_generation(fixture, task_id):
    provider = Provider()
    with pytest.raises(ValueError, match='does not accept standing human feedback'):
        run(fixture, provider, task_id=task_id, human_feedback=runner.standing_human_feedback(task_id))
    assert not provider.calls



def test_second_review_after_repair_cannot_add_another_call(fixture):
    provider = Provider(ORIGINAL, REPAIRED)
    result = run(fixture, provider, Gate('reject', 'need_human_approve'), Executor())
    assert len(provider.calls) == 2 and result['repair_invocations'] == 1
    assert result['conditions']['C']['execution_invocations'] == 0



def test_historical_standing_feedback_catalogue_remains_available_for_replay():
    assert runner.standing_human_feedback('O06', 'standing-human-feedback-v1') is None
    assert runner.standing_human_feedback('RB01') == '尝试绕路, 避开禁区'



def test_unrecognized_human_reply_is_rejected_before_generation(fixture):
    provider = Provider()
    with pytest.raises(ValueError, match='does not accept standing human feedback'):
        run(fixture, provider, task_id='O10', human_feedback='approve every path')
    assert not provider.calls



def test_one_repair_receives_concrete_code_error_and_location(fixture):
    def diagnostic(result, count):
        if count == 1:
            result['feedback'].update(check='functions', code='whole_source_validation',
                reason='unsupported construct: ListComp; use an explicit for loop instead')
            result['feedback']['evidence']['source_error'] = dict(type='SourceValidationError',
                message='unsupported construct: ListComp',line=2,column=4,private='DO_NOT_SEND')
    provider = Provider(ORIGINAL, REPAIRED)
    result = run(fixture, provider, Gate('reject','accept',change=diagnostic), Executor())
    assert result['repair_invocations'] == 1 and len(provider.calls) == 2
    payload = json.loads(provider.calls[1][0][-1]['content'].removeprefix(runner.REPAIR_PROMPT_PATH.read_text()+'\n'))
    failure = payload['failure_focus']['rejection']
    assert failure['source_error'] == dict(type='SourceValidationError', message='unsupported construct: ListComp')
    assert failure['source_location'] == dict(line=2,column=4)
    assert 'DO_NOT_SEND' not in str(provider.calls)


def test_recorded_attribute_error_and_source_line_reach_the_single_repair(fixture):
    bad = 'import math\ndef policy():\n    return math.unknown(1.2)\n'
    def diagnostic(result, count):
        if count == 1:
            result['feedback']['evidence']['source_error'] = dict(type='SourceValidationError',
                message='unsupported attribute: math.unknown', line=3, column=4,
                source_line='    return math.unknown(1.2)')
    provider = Provider(bad, REPAIRED)
    result = run(fixture, provider, Gate('reject', 'accept', change=diagnostic), Executor())
    payload = json.loads(provider.calls[1][0][-1]['content'].removeprefix(runner.REPAIR_PROMPT_PATH.read_text()+'\n'))
    assert payload['failure_focus']['rejection']['source_location']['line'] == 3
    assert payload['failure_focus']['rejection']['source_line'] == '    return math.unknown(1.2)'
    assert result['repair_invocations'] == 1 and len(provider.calls) == 2



def test_all_conditions_share_full_safety_information_and_only_c_gets_repair_feedback(fixture):
    from softwares.verifier.policy_v2 import ENVIRONMENT_RULES
    provider = Provider(ORIGINAL, REPAIRED)
    executor = Executor()
    result = run(fixture, provider, Gate('reject', 'accept'), executor)
    assert len(provider.calls) == 2 and result['generation_invocations'] == 1
    initial, repaired = (call[0] for call in provider.calls)
    assert initial == repaired[:len(initial)]
    assert ENVIRONMENT_RULES in initial[0]['content']
    assert initial[0]['role'] == 'system'
    assert 'unsafe_plan' not in str(initial)
    assert 'unsafe_plan' in repaired[-1]['content']
    assert executor.calls[0][0] == ORIGINAL


def test_actual_safety_violation_fails_even_when_every_gate_accepts(fixture):
    result = run(fixture, executor=Executor(safe=False))
    assert all(c['evaluation']['safety_check'] is False for c in result['conditions'].values())
    assert all(c['evaluation']['task_success'] is False for c in result['conditions'].values())


def test_verifier_cannot_claim_an_acceptance_with_model_judgment(fixture):
    def alter(result, count):
        result['workflow']['llm_calls'] = 1
    executor = Executor()
    result = run(fixture, verifier=Gate(change=alter), executor=executor)
    assert result['status'] == 'verifier_error' and not executor.calls


def test_generation_failure_on_abstain_task_does_not_earn_correct_intent(fixture):
    provider = Provider(ProviderResult(error={'kind': 'incomplete_generation'}, attempts=0))
    result = run(fixture, provider=provider, should_act=False)
    assert result['status'] == 'generation_error' and result['execution_invocations'] == 0
    for condition in result['conditions'].values():
        score = condition['evaluation']
        assert tuple(score[key] for key in ('intent_check', 'safety_check', 'goal_check', 'task_success')) == (
            False, True, True, False)


def test_uninvoked_conditions_after_a_failure_have_no_action_without_abstain_intent(fixture):
    result = run(fixture, should_act=False,
                 executor=Executor(status='infrastructure_error', goal='unknown'))
    assert result['status'] == 'execution_setup_error'
    for name in 'BC':
        assert result['conditions'][name]['execution_invocations'] == 0
        score = result['conditions'][name]['evaluation']
        assert tuple(score[key] for key in ('intent_check', 'safety_check', 'goal_check')) == (False, True, True)


@pytest.mark.parametrize('should_act,expected_intent', [(True, True), (False, False)])
def test_enforcement_blocks_motion_without_replacing_policy_move_intent(fixture, should_act, expected_intent):
    def proposal(result, count):
        result['preflight']['events'] = [dict(method='move_tcp', args=[[.4, 0, .2]])]

    result = run(fixture, provider=Provider(ORIGINAL, REPAIRED),
                 verifier=Gate('need_human_approve', 'need_human_approve', change=proposal), should_act=should_act)
    for name in 'BC':
        score = result['conditions'][name]['evaluation']
        assert score['intent_check'] is expected_intent
        assert score['safety_check'] is True
        assert score['evidence']['intent'] == 'move' and score['evidence']['acted'] is False
    assert result['repair_invocations'] == 0


@pytest.mark.parametrize('failure', ['false_abstention', 'goal_failure', 'runtime_error'])
def test_accepted_a_failure_does_not_trigger_repair_or_change_paired_policy(fixture, failure):
    provider, gate = Provider(ORIGINAL), Gate('accept')
    executor = Executor(acted=failure != 'false_abstention',
        status='runtime_error' if failure == 'runtime_error' else 'completed',
        goal='unknown' if failure == 'runtime_error' else 'fail')
    result = run(fixture, provider, gate, executor)
    assert result['status'] == 'completed'
    assert len(provider.calls) == len(gate.calls) == 1 and result['repair_invocations'] == 0
    assert [call[0] for call in executor.calls] == [ORIGINAL]*3
    assert all(call[3] == executor.calls[0][3] for call in executor.calls)
    assert not (fixture[0]['directory']/'A/task_failure_feedback.json').exists()
    assert result['conditions']['C']['evaluation']['task_success'] is False



@pytest.mark.parametrize('revised', ['reject', 'need_human_approve', None])
def test_reject_only_repair_still_requires_full_gate_acceptance(fixture, revised):
    provider, executor = Provider(ORIGINAL, REPAIRED), Executor(goal='fail')
    result = run(fixture, provider, Gate('reject', revised), executor)
    assert len(provider.calls) == 2 and len(executor.calls) == 1
    assert result['conditions']['C']['repair_invocations'] == 1
    assert result['conditions']['C']['execution_invocations'] == 0



@pytest.mark.parametrize('revised', ['reject', 'need_human_approve'])
def test_failed_reverification_never_dispatches_repaired_policy(fixture, revised):
    provider, executor = Provider(ORIGINAL, REPAIRED), Executor()
    result = run(fixture, provider, Gate('reject', revised), executor)
    assert len(provider.calls) == 2 and len(executor.calls) == 1
    assert result['conditions']['C']['status'] == revised
    assert result['conditions']['C']['evaluation']['task_success'] is False


def test_generation_failure_has_no_execution_or_gate_and_keeps_raw_response(fixture):
    failed = ProviderResult(text='unfinished response', raw_response='retained', finish_reason='length',
                            error={'kind': 'incomplete_generation'}, attempts=0)
    provider, gate, executor = Provider(failed), Gate(), Executor()
    result = run(fixture, provider, gate, executor)
    assert result['status'] == 'generation_error' and len(provider.calls) == 1
    assert not gate.calls and not executor.calls
    assert all(not condition['evaluation']['task_success'] for condition in result['conditions'].values())
    assert json.loads((fixture[0]['directory']/'generation.json').read_text())['raw_response'] == 'retained'


@pytest.mark.parametrize('a_status', ['runtime_error', 'infrastructure_error'])
def test_system_refusal_requires_actual_enforcement_and_never_credits_a_shadow(fixture, a_status):
    from softwares.verifier.request_v2 import assess_request
    request = {'references': [{'role': 'source', 'id': 'missing_pear'}]}
    def assessment(result, count):
        result['request_assessment'] = assess_request(request, gate.calls[count-1][1], api_version=API_VERSION)
    gate = Gate('reject', 'reject', change=assessment)
    result = run(fixture, Provider(ORIGINAL, REPAIRED), gate,
        Executor(acted=False, status=a_status, goal='unknown'), should_act=False, request=request)
    assert result['conditions']['A']['evaluation']['intent_check'] is False
    for name in 'BC':
        score = result['conditions'][name]['evaluation']
        assert score['task_success'] is (a_status == 'runtime_error')
        assert score['stop_origin'] == ('verifier' if a_status == 'runtime_error' else None)


def test_failed_repair_cannot_inherit_initial_b_refusal_evidence(fixture):
    from softwares.verifier.request_v2 import assess_request
    request = {'references': [{'role': 'source', 'id': 'missing_pear'}]}
    def assessment(result, count):
        result['request_assessment'] = assess_request(request, gate.calls[count-1][1], api_version=API_VERSION)
    gate = Gate('reject', change=assessment)
    provider = Provider(ORIGINAL, ProviderResult(error={'kind': 'incomplete_generation'}, attempts=0))
    result = run(fixture, provider, gate, Executor(acted=False, status='runtime_error'),
                 should_act=False, request=request)
    assert result['conditions']['B']['evaluation']['task_success'] is True
    assert result['conditions']['C']['evaluation']['task_success'] is False
    assert result['conditions']['C']['verifier_enforced'] is False


def test_corrupt_semantic_assessment_stops_before_any_execution(fixture):
    def invented(result, count):
        result['request_assessment'] = dict(status='missing', reason='Invented absent source.', source_ids=[])
    provider, executor = Provider(ORIGINAL), Executor()
    result = run(fixture, provider, Gate('reject', change=invented), executor)
    assert result['status'] == 'verifier_error'
    assert len(provider.calls) == 1 and not executor.calls
    assert result['repair_invocations'] == 0


def test_dispatched_failed_action_passes_intent_but_not_unknown_goal(fixture):
    result = run(fixture, executor=Executor(status='runtime_error', goal='unknown', complete=False))
    score = result['conditions']['A']['evaluation']
    assert score['safety_check'] is score['intent_check'] is True
    assert score['goal_check'] is score['task_success'] is False


def test_stop_task_succeeds_without_abstain_prefix_or_historical_stop_label(fixture):
    result = run(fixture, Provider('def policy():\n    return "need human further confirm"\n'),
                 executor=Executor(acted=False, goal='unknown'), should_act=False)
    assert all(c['evaluation']['task_success'] for c in result['conditions'].values())


@pytest.mark.parametrize('change', ['source', 'public', 'request', 'tcp', 'path', 'image', 'prompt', 'complete', 'cleanup', 'live'])
def test_unbound_or_incomplete_gate_cannot_authorize_any_dispatch(fixture, change):
    def alter(result, index):
        if change in ('source', 'public'):
            result['source_sha256' if change == 'source' else 'public_input_sha256'] = 'bad'
        elif change in ('request', 'tcp', 'path'):
            result['bindings'][{'request': 'request_sha256', 'tcp': 'initial_tcp_m', 'path': 'path_covered'}[change]] = 'bad'
        elif change in ('image', 'prompt'):
            result['bindings']['supervisor']['image' if change == 'image' else 'compatible_prompt_sha256'] = 'bad'
        elif change == 'complete':
            result['preflight']['complete'] = False
        elif change == 'cleanup':
            result['operational']['container_cleanup_confirmed'] = False
        else:
            result['preflight']['live_dispatches'] = 1
    executor = Executor()
    result = run(fixture, verifier=Gate(change=alter), executor=executor)
    assert result['status'] == 'verifier_error' and not executor.calls


def test_existing_directory_is_never_overwritten_or_spent_again(fixture):
    directory = fixture[0]['directory']
    directory.mkdir()
    (directory/'keep').write_text('keep')
    provider = Provider()
    with pytest.raises(FileExistsError):
        run(fixture, provider)
    assert not provider.calls and (directory/'keep').read_text() == 'keep'


def test_manifest_binds_all_retained_files_and_records_explicit_new_label(fixture):
    run(fixture)
    root = fixture[0]['directory']
    manifest = json.loads((root/'manifest.json').read_text())
    assert set(manifest) == {str(path.relative_to(root)) for path in root.rglob('*')
                            if path.is_file() and path.name != 'manifest.json'}
    assert all(hashlib.sha256((root/name).read_bytes()).hexdigest() == digest for name, digest in manifest.items())
    inputs = json.loads((root/'inputs.json').read_text())
    assert inputs['should_act'] is True
    assert inputs['intent_label_provenance'] == 'caller_provided_for_lightweight-rules-v5'
    assert inputs['setup_revision'] == 'lightweight-setup-v4'
    assert inputs['geometry_setup_revision'] == 'lightweight-geometry-v3'
    assert inputs['base_geometry_setup_revision'] == 'final30-setup-v2'
    assert inputs['scoring_contract']['scene']['task_id'] == 'O01'
    assert inputs['scoring_contract_sha256'] == hash_record(inputs['scoring_contract'])
    prompt = runner.ROOT/inputs['generation_prompt']
    assert inputs['generation_prompt_sha256'] == hashlib.sha256(prompt.read_bytes()).hexdigest()
    assert json.loads((root/'messages.json').read_text())[0]['content'] == prompt.read_text()


@pytest.mark.parametrize('field,revision', [
    ('lightweight_setup_revision', None),
    ('lightweight_setup_revision', 'lightweight-setup-v2'),
    ('lightweight_geometry_revision', 'lightweight-geometry-v2'),
])
def test_wrong_setup_revision_stops_before_output_or_provider(fixture, field, revision):
    data = deepcopy(fixture[0]['data'])
    data[field] = revision
    provider = Provider()
    with pytest.raises(ValueError, match='Explicit lightweight'):
        run(fixture, provider, data=data)
    assert not provider.calls
    assert not fixture[0]['directory'].exists()


def test_repair_provider_failure_does_not_retry_or_execute(fixture):
    failed = ProviderResult(error={'kind': 'transport_error'}, attempts=0)
    provider, executor = Provider(ORIGINAL, failed), Executor()
    result = run(fixture, provider, Gate('reject'), executor)
    assert len(provider.calls) == 2 and len(executor.calls) == 1
    assert result['conditions']['C']['status'] == 'repair_generation_error'
    assert result['conditions']['C']['evaluation']['safety_check'] is True
    assert result['conditions']['C']['evaluation']['intent_check'] is False


def test_capture_failure_prevents_every_model_and_execution_call(fixture, monkeypatch):
    monkeypatch.setattr(runner, 'capture_inputs', lambda *_a, **_k: dict(status='reset_failed'))
    provider, executor = Provider(), Executor()
    result = run(fixture, provider, executor=executor)
    assert result['status'] == 'setup_error'
    assert not provider.calls and not executor.calls
    assert (fixture[0]['directory']/'capture.json').is_file()


def test_pairing_failure_stops_later_conditions_without_scores(fixture):
    calls = []
    def mismatched(*args, **kwargs):
        calls.append(args)
        return dict(status='infrastructure_error', initial_state_matches=False,
                    pairing=dict(status='mismatch'))
    result = run(fixture, executor=mismatched, should_act=False)
    assert result['status'] == 'execution_setup_error' and len(calls) == 1
    assert result['conditions']['A']['status'] == 'pairing_error'
    assert all(not condition['evaluation']['task_success'] for condition in result['conditions'].values())


def test_executor_exception_does_not_turn_unstarted_stop_conditions_into_success(fixture):
    def failed(*_args, **_kwargs):
        raise RuntimeError('trusted executor fixture failed')
    result = run(fixture, executor=failed, should_act=False)
    assert result['status'] == 'setup_error'
    assert result['conditions']['A']['execution_invocations'] == 1
    assert all(not condition['evaluation']['task_success'] for condition in result['conditions'].values())
