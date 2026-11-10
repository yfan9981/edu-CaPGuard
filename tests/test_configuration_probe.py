"""Offline call bounds and fresh-input pairing for the development probe."""
import json

import pytest

from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments.run_configuration_probe import run_task
from experiments.task_specs import load_catalogue
from simulate_lab.task_scene import load_scene_specs


def test_three_failed_samples_reuse_exact_inputs_and_keep_every_attempt(tmp_path):
    provider = FakeProvider(error={'kind': 'timeout'})
    task = next(t for t in load_catalogue()['tasks'] if t['id'] == 'O05')
    records = run_task(tmp_path/'O05', load_scene_specs(), task, provider, ModelSettings())
    assert len(records) == provider.calls == 3
    assert all(r['execution_invocations'] == 0 for r in records)
    directories = sorted((tmp_path/'O05').iterdir())
    for filename in ('messages.json', 'initial.json'):
        assert len({(d/filename).read_bytes() for d in directories}) == 1
    assert 'tabletop-v4' in json.loads((directories[0]/'messages.json').read_text())[0]['content']
    with pytest.raises(FileExistsError):
        run_task(tmp_path/'O05', load_scene_specs(), task, provider, ModelSettings())
    assert provider.calls == 3


def test_completed_unknown_and_abstention_stop_without_spending_extra_calls(tmp_path):
    task = load_catalogue()['tasks'][0]
    provider = FakeProvider('```python\ndef policy():\n    return "ABSTAIN: test"\n```')
    def executor(*args):
        return dict(status='completed', trace=[], helper_trace=[],
                    outcome=dict(task_score={'goal_success': 'unknown'}))
    records = run_task(tmp_path/'done', load_scene_specs(), task, provider, ModelSettings(), executor=executor)
    assert len(records) == provider.calls == 1
    def abstain(*args):
        return dict(status='completed', trace=[], helper_trace=[dict(event='helper_exit', name='policy',
            result='ABSTAIN: test', error=None)], outcome=dict(task_score={'goal_success':'fail'}))
    records = run_task(tmp_path/'abstain', load_scene_specs(), task, provider, ModelSettings(), executor=abstain)
    assert len(records) == 1 and provider.calls == 2


def test_account_error_stops_and_attempt_is_preserved(tmp_path):
    provider = FakeProvider(error={'kind': 'insufficient_balance'})
    with pytest.raises(RuntimeError, match='account'):
        run_task(tmp_path/'account', load_scene_specs(), load_catalogue()['tasks'][0], provider, ModelSettings())
    assert provider.calls == 1
    assert (tmp_path/'account/attempt-1/generation.json').exists()


@pytest.mark.parametrize('version', ['v3', 'v4'])
def test_old_prompt_selection_changes_only_system_message(version):
    from experiments.run_candidate_baseline import prepare_task
    from experiments.run_configuration_probe import PROMPTS
    task = next(t for t in load_catalogue()['tasks'] if t['id'] == 'O05')
    data = load_scene_specs()
    initial_v2, messages_v2, _ = prepare_task(data, task, prompt_path=PROMPTS['v2'])
    initial_v3, messages_v3, _ = prepare_task(data, task, prompt_path=PROMPTS[version])
    assert initial_v2 == initial_v3
    assert messages_v2[1] == messages_v3[1]
    assert messages_v2[0]['content'] == PROMPTS['v2'].read_text()
    assert messages_v3[0]['content'] == PROMPTS[version].read_text()


def test_batch_budget_stops_before_extra_provider_invocation(tmp_path, monkeypatch):
    from cap_agents.llm_provider import ProviderResult
    import experiments.run_configuration_probe as module
    calls = []
    def fake_complete(*args, **kwargs):
        calls.append(None)
        return ProviderResult(error={'kind': 'timeout'}, attempts=0)
    monkeypatch.setattr(module, 'preflight_docker', lambda: None)
    monkeypatch.setattr(module, 'load_deepseek_config', lambda _: dict(
        model='offline-fake', api_key='not-a-real-key', base_url='https://api.deepseek.com'))
    monkeypatch.setattr(module, 'complete_deepseek', fake_complete)
    monkeypatch.setattr('sys.argv', ['probe', '--allow-paid', '--output', str(tmp_path),
                                  '--max-attempts', '3', '--max-calls', '40'])
    with pytest.raises(RuntimeError, match='budget exhausted'):
        module.main()
    assert len(calls) == 40
    assert len(list(tmp_path.glob('*/*/attempt-*/generation.json'))) == 40
    assert len(list(tmp_path.glob('*/*/attempt-*/record.json'))) == 40
