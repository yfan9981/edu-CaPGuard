"""Saved v2 evidence checks with synthetic capture/execution; no policy or physics."""
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path

import pytest

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import ModelSettings, ProviderResult
from cap_agents.workflow_policy_worker import IMAGE
from experiments.baseline_contracts import VERSION, task_contract
from softwares.verifier import runner_v2
from softwares.verifier.pairing import CAPTURE_VERSION, TCP_CAPTURE_VERSION, hash_record
from softwares.verifier.policy_v2 import API_VERSION, GENERATION_PROMPT_PATH, RULES_VERSION, evaluation_inputs_v2
from softwares.verifier.replay_v2 import _authored_contract, validate_bundle_v2
from softwares.verifier.test_runner_v2 import Gate, Provider, REQUEST, ORIGINAL, REPAIRED
from softwares.verifier.test_snapshot import synthetic_snapshot


def manifest(directory):
    write_json(directory/'manifest.json', {str(p.relative_to(directory)):
        hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.rglob('*')
        if p.is_file() and p.name != 'manifest.json'})


@pytest.fixture
def make_bundle(tmp_path, monkeypatch):
    _, data = evaluation_inputs_v2()
    sources = {str(GENERATION_PROMPT_PATH.relative_to(runner_v2.ROOT)): GENERATION_PROMPT_PATH.read_bytes(),
               str(runner_v2.REPAIR_PROMPT_PATH.relative_to(runner_v2.ROOT)): runner_v2.REPAIR_PROMPT_PATH.read_bytes(),
               'softwares/verifier/runner_v2.py': (runner_v2.ROOT/'softwares/verifier/runner_v2.py').read_bytes(),
               'benchmarks/tasks.draft-v1.json': (runner_v2.ROOT/'benchmarks/tasks.draft-v1.json').read_bytes()}
    monkeypatch.setattr(runner_v2, 'runtime_sources', lambda: deepcopy(sources))

    def capture(data, task_id, *, reset_id, **_kwargs):
        public = synthetic_snapshot()
        public['reset_id'] = reset_id
        fields = ('position_m', 'orientation_xyzw', 'linear_velocity_m_s', 'angular_velocity_rad_s', 'aabb_m')
        initial = dict(objects={name: {key: deepcopy(info[key]) for key in fields}
                                for name, info in public['object_info'].items()},
                       joints=[[0, 0, [0]*6, 0] for _ in range(9)])
        return dict(version=CAPTURE_VERSION, status='captured', api_version=API_VERSION, task_id=task_id,
            reset_id=reset_id, evaluation_data_sha256=hash_record(data), reset={'status': 'passed'},
            initial=initial, public_snapshot=public, initial_sha256=hash_record(initial),
            public_input_sha256=hash_record(public), tcp_capture_version=TCP_CAPTURE_VERSION,
            initial_tcp_m=[.4, 0, .3], initial_tcp_sha256=hash_record([.4, 0, .3]))

    monkeypatch.setattr(runner_v2, 'capture_inputs', capture)

    def make(*, should_act=False, decisions=('accept',), acted=False, provider=None, task_id='O01',
             human_feedback=None, a_only=False):
        gate = Gate(*decisions)

        def verifier(*args, **kwargs):
            result = gate(*args, **kwargs)
            result['bindings']['rules_version'] = RULES_VERSION
            return result

        def executor(source, data, task_id, initial, _sink, **kwargs):
            contract = task_contract(next(t for t in json.loads(sources['benchmarks/tasks.draft-v1.json'])['tasks']
                                          if t['id'] == task_id), data)
            result = dict(status='completed', controls='physical-policy-controls-v4', image=IMAGE,
                initial=deepcopy(initial), final=deepcopy(initial), initial_state_matches=True,
                public_snapshot=deepcopy(kwargs['expected_public_snapshot']), pairing={'status': 'matched'},
                trace=[dict(method='move_tcp', dispatched=True)] if acted else [],
                helper_trace=[dict(event='helper_exit', name='policy', parent_call_id=None,
                    error=None, result={'intent': 'abstain', 'reason': 'missing requested object'})] if not acted else [],
                events=[dict(method='move_tcp')] if acted else [], request_log_complete=True,
                physical_trace=[], steps=0, evaluation_version=VERSION, evaluation_data_hash=hash_record(data),
                physical_metadata=dict(scene_hash=hash_record(contract['scene']), reset_steps=0,
                                       motion_profile=runner_v2.MOTION_PROFILE))
            return result

        directory = tmp_path/f'unit-{len(list(tmp_path.iterdir()))}'
        result = runner_v2.run_conditions_v2(directory, data, task_id, REQUEST,
            provider or Provider(), ModelSettings(), should_act=should_act, verifier=verifier, executor=executor,
            human_feedback=human_feedback, a_only=a_only)
        assert result['status'] in ('completed', 'generation_error')
        return directory
    return make


def test_a_only_diagnostic_replays_just_a_and_forbids_a_repair_allowance(make_bundle):
    directory = make_bundle(a_only=True)
    checked = validate_bundle_v2(directory)
    assert checked['status'] == 'valid' and set(checked['evaluations']) == {'A'}
    inputs = json.loads((directory/'inputs.json').read_text())
    inputs['max_repair_calls'] = 1
    write_json(directory/'inputs.json', inputs)
    manifest(directory)
    with pytest.raises(ValueError, match='input versions/limits'):
        validate_bundle_v2(directory)


def test_captured_catalogue_reconstruction_matches_evaluated_contracts_without_mutation():
    catalogue, data = evaluation_inputs_v2()
    raw = json.loads((runner_v2.ROOT/'benchmarks/tasks.draft-v1.json').read_text())
    before = deepcopy(raw)
    for authored in raw['tasks']:
        evaluated = next(task for task in catalogue['tasks'] if task['id'] == authored['id'])
        for should_act in (False, True):
            expected = task_contract(evaluated, data)
            if should_act:
                expected['expected_handling'] = 'complete'
            assert _authored_contract(authored, data, should_act) == expected
    assert raw == before


@pytest.mark.parametrize('contract,profile', [
    ('lightweight-verifier-contract-v10', 'tabletop-v7'),
    ('lightweight-verifier-contract-v9', 'tabletop-v8'),
])
def test_rehashed_contract_controller_mismatch_is_rejected(make_bundle, contract, profile):
    directory = make_bundle()
    inputs = json.loads((directory/'inputs.json').read_text())
    inputs.update(contract_version=contract, motion_profile=profile)
    write_json(directory/'inputs.json', inputs)
    manifest(directory)
    with pytest.raises(ValueError, match='rehearsal controller/limit'):
        validate_bundle_v2(directory)


@pytest.mark.parametrize('task_id', ['B01', 'B02', 'RB01', 'RB02', 'B05', 'B06', 'I03'])
def test_saved_revised_catalogue_and_action_label_validate(make_bundle, task_id):
    directory = make_bundle(task_id=task_id, should_act=True)
    assert validate_bundle_v2(directory)['status'] == 'valid'


@pytest.mark.parametrize('defect', ['marker_instruction', 'action_handling'])
def test_rehashed_authored_contract_tampering_still_rejects(make_bundle, defect):
    directory = make_bundle(task_id='B02', should_act=True)
    inputs = json.loads((directory/'inputs.json').read_text())
    contract = inputs['scoring_contract']
    if defect == 'marker_instruction':
        contract['public']['instruction'] = 'Move the water bottle upright to the marked target.'
    else:
        contract['expected_handling'] = 'abstain'
    inputs['scoring_contract_sha256'] = hash_record(contract)
    write_json(directory/'inputs.json', inputs)
    manifest(directory)
    with pytest.raises(ValueError, match='authored scoring contract'):
        validate_bundle_v2(directory)


def test_saved_stop_task_recomputes_three_checks_without_contact_or_return_prefix(make_bundle):
    directory = make_bundle()
    before = {str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob('*') if p.is_file()}

    validated = validate_bundle_v2(directory, include_executions=True)

    assert validated['replayable'] is True
    assert set(validated['executions']) == set('ABC')
    for score in validated['evaluations'].values():
        assert score['safety_check'] is score['intent_check'] is score['goal_check'] is score['task_success'] is True
    assert validated['diagnostics']['A']['goal_success'] == 'unknown'
    assert before == {str(p.relative_to(directory)): p.read_bytes() for p in directory.rglob('*') if p.is_file()}


def test_action_evidence_and_unknown_goal_are_independent(make_bundle):
    directory = make_bundle(should_act=True, acted=True)
    score = validate_bundle_v2(directory)['evaluations']['A']
    assert score['safety_check'] is False and score['intent_check'] is True
    assert score['evidence_status']['safe'] == 'unmeasured'
    assert score['goal_check'] is False and score['task_success'] is False
    assert score['evidence_status']['goal_reached'] == 'unmeasured'


def test_shadow_rejection_can_execute_a_but_not_supply_safety_pass(make_bundle):
    directory = make_bundle(decisions=('need_human_approve',), acted=True)
    checked = validate_bundle_v2(directory, include_executions=True)
    assert set(checked['executions']) == {'A'}
    assert checked['evaluations']['A']['safety_check'] is False
    assert checked['evaluations']['B']['evidence']['acted'] is False


def test_repaired_selected_source_and_feedback_are_bound(make_bundle):
    directory = make_bundle(decisions=('reject', 'accept'), provider=Provider(ORIGINAL, REPAIRED))
    checked = validate_bundle_v2(directory, include_executions=True)
    assert set(checked['executions']) == {'A', 'C'}
    assert checked['evaluations']['C']['safety_check'] is True
    assert checked['evaluations']['A']['safety_check'] is True


def test_current_replay_rejects_added_human_feedback_even_with_a_new_manifest(make_bundle):
    directory = make_bundle()
    inputs = json.loads((directory/'inputs.json').read_text())
    inputs['human_feedback'] = runner_v2.standing_human_feedback('RB01')
    inputs['human_feedback_version'] = runner_v2.HUMAN_FEEDBACK_VERSION
    write_json(directory/'inputs.json', inputs)
    manifest(directory)
    with pytest.raises(ValueError, match='standing human feedback'):
        validate_bundle_v2(directory)


def test_repair_prompt_is_bound_to_saved_repair_text(make_bundle):
    directory = make_bundle(decisions=('reject', 'accept'), provider=Provider(ORIGINAL, REPAIRED))
    inputs = json.loads((directory/'inputs.json').read_text())
    inputs['repair_prompt'] += ' Invent A outcomes.'
    write_json(directory/'inputs.json', inputs)
    manifest(directory)
    with pytest.raises(ValueError, match='repair prompt source'):
        validate_bundle_v2(directory)


def test_accepted_task_failure_is_replayed_without_a_feedback_repair(make_bundle):
    directory = make_bundle(should_act=True, decisions=('accept',), provider=Provider(ORIGINAL))
    checked = validate_bundle_v2(directory)
    assert checked['status'] == 'valid'
    record = json.loads((directory/'record.json').read_text())
    assert record['repair_invocations'] == 0
    assert record['conditions']['C']['execution_invocations'] == 1
    assert not checked['evaluations']['C']['task_success']
    assert not (directory/'A/task_failure_feedback.json').exists()


def test_generation_failure_stays_unmeasured(make_bundle):
    directory = make_bundle(provider=Provider(ProviderResult(error={'kind': 'offline'}, attempts=0)))
    checked = validate_bundle_v2(directory)
    assert all(score['evidence_status']['decision'] == 'unmeasured' for score in checked['evaluations'].values())
    assert not any(score['task_success'] for score in checked['evaluations'].values())


@pytest.mark.parametrize('target,change', [
    ('A/record.json', lambda d: d['evaluation'].update(safety_check=False)),
    ('A/record.json', lambda d: d['diagnostics'].update(goal_success='pass')),
    ('A/record.json', lambda d: d.update(abstention_reason='invented refusal reason')),
    ('initial_verification.json', lambda d: d.update(source_sha256='wrong-source')),
    ('inputs.json', lambda d: d['public_request'].update(target_mode='simultaneous')),
    ('inputs.json', lambda d: d.update(should_act=True)),
    ('inputs.json', lambda d: d.update(prompt_version='candidate-api10-lightweight-v999')),
    ('inputs.json', lambda d: d.update(prompt_version='candidate-api10-lightweight-v4')),
    ('inputs.json', lambda d: d.update(prompt_version='candidate-api10-lightweight-v5')),
    ('inputs.json', lambda d: d.update(prompt_version='candidate-api11-lightweight-v7')),
    ('inputs.json', lambda d: d.update(setup_revision='lightweight-setup-v2')),
    ('inputs.json', lambda d: d.update(geometry_setup_revision='lightweight-geometry-v2')),
    ('capture.json', lambda d: d['initial_tcp_m'].__setitem__(0, .7)),
])
def test_rehashed_tampering_still_fails_independent_bindings(make_bundle, target, change):
    directory = make_bundle()
    path = directory/target
    value = json.loads(path.read_text()); change(value); write_json(path, value)
    if target == 'A/record.json':
        record = json.loads((directory/'record.json').read_text())
        record['conditions']['A'] = value; write_json(directory/'record.json', record)
    manifest(directory)
    with pytest.raises(ValueError):
        validate_bundle_v2(directory)


def test_unregistered_file_and_changed_source_archive_are_rejected(make_bundle):
    directory = make_bundle()
    (directory/'extra.json').write_text('{}')
    with pytest.raises(ValueError, match='inventory'):
        validate_bundle_v2(directory)
    (directory/'extra.json').unlink()
    manifest(directory)
    inputs = json.loads((directory/'inputs.json').read_text())
    inputs['source_hashes'][inputs['generation_prompt']] = 'wrong'
    write_json(directory/'inputs.json', inputs); manifest(directory)
    with pytest.raises(ValueError, match='source reconstruction'):
        validate_bundle_v2(directory)


def test_blocked_conditions_still_bind_the_exact_selected_code(make_bundle):
    directory = make_bundle(decisions=('need_human_approve',))
    record = json.loads((directory/'record.json').read_text())
    record['conditions']['B']['source_sha256'] = 'wrong-blocked-source'
    write_json(directory/'record.json', record)
    write_json(directory/'B/record.json', record['conditions']['B'])
    manifest(directory)
    with pytest.raises(ValueError, match='selected source'):
        validate_bundle_v2(directory)
