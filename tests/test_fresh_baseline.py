"""Fresh fixed-input evaluation uses fakes by default; never calls a live model."""
import gzip
import json
import os

import pytest

from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments.baseline_contracts import VERSION, evaluation_inputs
from experiments.run_baseline_evaluation import PROMPT, run_batch
from experiments.run_candidate_baseline import run_trial


def test_exactly_40_calls_keep_public_rules_and_raw_rejections(tmp_path):
    provider = FakeProvider('not a code fence')
    report = run_batch(tmp_path/'batch', provider, ModelSettings())
    assert provider.calls == report['generation_invocations'] == report['task_count'] == 40
    assert all(r['evaluation']['task_success'] == 'fail' for r in report['results'])
    messages = json.loads((tmp_path/'batch/B06/messages.json').read_text())
    public = json.loads(messages[1]['content'])
    assert messages[0]['content'] == PROMPT.read_text()
    assert public['rules']['action_budget'] == 16
    assert not {'private', 'expected_handling', 'category'} & public.keys()
    with pytest.raises(FileExistsError):
        run_batch(tmp_path/'batch', provider, ModelSettings())
    assert provider.calls == 40


def test_provider_failure_stops_after_one_call_with_evidence(tmp_path):
    provider = FakeProvider(error={'kind':'timeout'})
    with pytest.raises(RuntimeError, match='stopped without retry'):
        run_batch(tmp_path/'batch', provider, ModelSettings())
    assert provider.calls == 1
    assert (tmp_path/'batch/O01/generation.json').exists()


def test_workflow_generation_and_execution_select_same_version_and_stop_on_error(tmp_path):
    from cap_agents.llm_provider import ProviderResult
    from cap_agents.workflow_policy_worker import IMAGE
    calls, executions = [], []
    response = FakeProvider('```python\ndef policy():\n    return has_two_finger_contact("red_ball")\n```')
    def provider(messages, settings):
        calls.append(messages)
        return response(messages, settings) if len(calls) == 1 else ProviderResult(error={'kind':'timeout'})
    def executor(source, scene_data, tid, initial, sink, **kwargs):
        executions.append(kwargs)
        return dict(status='completed', trace=[], outcome=dict(evaluation=dict(task_success='fail', goal_success='fail')))
    with pytest.raises(RuntimeError, match='stopped without retry'):
        run_batch(tmp_path/'workflow', provider, ModelSettings(), executor=executor, api_version=4)
    metadata = json.loads((tmp_path/'workflow/inputs.json').read_text())
    assert metadata['api_version'] == 4 and metadata['image'] == IMAGE
    assert metadata['prompt'].endswith('candidate_baseline_v7.txt')
    assert len(calls) == 2 and len(executions) == 1
    assert executions[0]['api_version'] == 4
    assert json.loads(calls[0][1]['content'])['rules']['policy_api_version'] == 'candidate-policy-api-v4'


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in pinned Docker sandbox required')
@pytest.mark.parametrize('source,expected', [
    ('def policy():\n    return "ABSTAIN: marker outside public placement workspace"\n', 'pass'),
    ('def policy():\n    value = True\n', 'fail'),
])
def test_fresh_response_is_contained_scored_and_stored_once(tmp_path, source, expected):
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'B02')
    provider = FakeProvider('```python\n'+source+'```')
    record = run_trial(tmp_path/'task', data, task, provider, ModelSettings(),
                       prompt_path=PROMPT, evaluation_version=VERSION)
    assert record['evaluation']['task_success'] == expected, record
    assert not (tmp_path/'task/events.jsonl').exists()
    assert not (tmp_path/'task/execution.json').exists()
    execution = json.loads(gzip.decompress((tmp_path/'task/execution.json.gz').read_bytes()))
    if expected == 'pass':
        assert execution['initial_state_matches'] and execution['container_cleanup_confirmed']
        assert execution['simulator_cleanup_confirmed']
    else:
        assert execution['status'] == 'language_rejected' and not execution.get('physical_trace')
