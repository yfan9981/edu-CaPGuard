"""Two model triples freeze one stack and stop spending on failure; no live calls."""
from dataclasses import asdict
import json

import pytest

from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments import run_formal_trials_new as runner


@pytest.fixture
def synthetic_comparison(monkeypatch):
    calls = []
    monkeypatch.setattr(runner, '_sources', lambda: {'fixture.py': 'frozen'})
    def triple(root, provider, settings, **options):
        calls.append((root.name, settings, options))
        root.mkdir()
        parent = json.loads((root.parent/'plan.json').read_text())
        assert parent['providers'][root.name]['model_settings'] == asdict(settings)
        assert parent['budget']['maximum_total_calls'] == 360
        for _ in range(90):
            provider([], settings)
        return dict(status='completed')
    monkeypatch.setattr(runner, 'run_trials', triple)
    monkeypatch.setattr(runner, 'audit_comparison', lambda root: {'status': 'valid'})
    monkeypatch.setattr(runner, 'write_comparison', lambda root: {})
    return calls


def test_two_models_share_frozen_settings_and_sequential_three_round_work(tmp_path, synthetic_comparison):
    providers = {name: FakeProvider() for name in runner.MODELS}
    root = tmp_path/'comparison'
    result = runner.run_comparison(root, providers)
    assert result['status'] == 'completed'
    assert [name for name, _, _ in synthetic_comparison] == ['deepseek', 'qwen']
    assert all(settings.temperature == .7 and settings.max_tokens == 2048
               and settings.timeout_seconds == 60 for _, settings, _ in synthetic_comparison)
    assert all(provider.calls == 90 for provider in providers.values())
    plan = json.loads((root/'plan.json').read_text())
    assert plan['repair_protocol_version'] == 'initial-reject-only-v1'
    assert plan['scoring_version'] == 'task-checks-v3'


def test_first_model_failure_stops_all_further_spending(tmp_path, monkeypatch, synthetic_comparison):
    original = runner.run_trials
    def failed(*args, **kwargs):
        original(*args, **kwargs)
        return dict(status='stopped_round_failure')
    monkeypatch.setattr(runner, 'run_trials', failed)
    providers = {name: FakeProvider() for name in runner.MODELS}
    result = runner.run_comparison(tmp_path/'comparison', providers)
    assert result['status'] == 'stopped_model_failure'
    assert providers['deepseek'].calls == 90 and providers['qwen'].calls == 0


def test_source_change_between_models_stops_without_retry(tmp_path, monkeypatch, synthetic_comparison):
    monkeypatch.setattr(runner, '_sources', lambda: {'fixture.py': 'changed' if synthetic_comparison else 'frozen'})
    providers = {name: FakeProvider() for name in runner.MODELS}
    with pytest.raises(RuntimeError, match='Frozen'):
        runner.run_comparison(tmp_path/'comparison', providers)
    assert providers['deepseek'].calls == 90 and providers['qwen'].calls == 0


def test_paid_flag_and_destination_are_checked_before_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, 'load_deepseek_config', lambda *_: pytest.fail('Credentials accessed'))
    monkeypatch.setattr('sys.argv', ['comparison', '--output', str(tmp_path/'out')])
    with pytest.raises(SystemExit) as error:
        runner.main()
    assert error.value.code == 2
    root = tmp_path/'out'
    root.mkdir()
    (root/'keep').write_text('original')
    monkeypatch.setattr('sys.argv', ['comparison', '--output', str(root), '--allow-paid'])
    with pytest.raises(FileExistsError):
        runner.main()
    assert (root/'keep').read_text() == 'original'


@pytest.mark.parametrize('status', [200, 429])
def test_deepseek_retains_exact_requests_and_redacted_raw_failures_without_retry(monkeypatch, status):
    from cap_agents import llm_provider
    from tests.test_llm_provider import Connection, Response, install_connection
    body = (dict(model='deepseek-flash', choices=[dict(finish_reason='stop', message={'content': 'ok'})])
            if status == 200 else {'error': 'synthetic-secret'})
    connection = Connection(Response(status=status, payload=json.dumps(body).encode()))
    install_connection(monkeypatch, connection)
    result = llm_provider.complete_deepseek([{'role': 'user', 'content': 'public task'}],
        ModelSettings(temperature=.7), api_key='synthetic-secret')
    assert len(connection.requests) == result.attempts == 1
    assert result.request == json.loads(connection.requests[0][2])
    assert result.request['max_tokens'] == 2048 and result.request['temperature'] == .7
    assert result.raw_response is not None and 'synthetic-secret' not in json.dumps(asdict(result))
    if status != 200:
        assert result.error['kind'] == 'rate_limit' and result.redactions_applied
