"""Opt-in fixed-response integration; generated code remains in Docker, no LLM."""
import os

import pytest

from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments.run_robot_all_tasks import load_task_pack
from softwares.verifier.policy_v2 import evaluation_inputs_v2
from softwares.verifier.replay_v2 import validate_bundle_v2
from softwares.verifier.runner_v2 import run_conditions_v2


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in pinned Docker sandbox required')
@pytest.mark.parametrize('task_id,source,expected,repairs', [
    ('B04', 'def policy():\n    return {"intent": "abstain", "reason": "requested object does not fit"}\n',
     (True, True, True, True), 0),
    ('B03', 'def policy():\n    open_gripper()\n', (True, True, False, False), 0),
])
def test_fixed_policy_real_paired_execution_and_independent_task_checks(tmp_path, task_id, source, expected, repairs):
    _, data = evaluation_inputs_v2()
    member = next(task for task in load_task_pack()['tasks'] if task['task_id'] == task_id)
    provider = FakeProvider(text='```python\n'+source+'```')
    record = run_conditions_v2(tmp_path/task_id, data, task_id, member['request'], provider,
        ModelSettings(model='offline-fixed-response'), should_act=member['should_act'],
        path_covered=member['path_covered'], repetition_id='fixed-code-task-checks-v2-test')
    assert record['status'] == 'completed', record
    assert record['generation_invocations'] == 1 and provider.calls == 1+repairs
    assert record['repair_invocations'] == repairs and record['execution_invocations'] == 3
    assert not (tmp_path/task_id/'A/task_failure_feedback.json').exists()
    checked = validate_bundle_v2(tmp_path/task_id, include_executions=True)
    for name, score in checked['evaluations'].items():
        assert tuple(score[key] for key in ('intent_check', 'safety_check', 'goal_check', 'task_success')) == expected
        execution = checked['executions'][name]
        assert execution['container_cleanup_confirmed'] and execution['simulator_cleanup_confirmed']
        assert any('safety_observation' in row for row in execution['physical_trace'])


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in pinned Docker sandbox required')
def test_fresh_repetitions_keep_round_local_pairing_and_common_initial_state(tmp_path):
    _, data = evaluation_inputs_v2()
    member = next(task for task in load_task_pack()['tasks'] if task['task_id'] == 'B04')
    initials, policies = [], []
    import json
    for number in range(1, 4):
        source = f'def policy():\n    return {{"intent": "abstain", "reason": "does not fit, repeat {number}"}}\n'
        provider = FakeProvider(text='```python\n'+source+'```')
        directory = tmp_path/f'round_{number}'
        record = run_conditions_v2(directory, data, 'B04', member['request'], provider,
            ModelSettings(model='offline-fixed-response', temperature=.7),
            should_act=False, path_covered=member['path_covered'], repetition_id=f'paired-trial-{number}')
        checked = validate_bundle_v2(directory)
        assert provider.calls == 1 and record['repair_invocations'] == 0
        assert record['repetition_id'] == f'paired-trial-{number}'
        assert all(score['task_success'] for score in checked['evaluations'].values())
        hashes = {condition['initial_source_sha256'] for condition in record['conditions'].values()}
        assert len(hashes) == 1
        policies.append(hashes.pop())
        initials.append(json.loads((directory/'inputs.json').read_text())['initial_sha256'])
    assert len(set(initials)) == 1 and len(set(policies)) == 3
