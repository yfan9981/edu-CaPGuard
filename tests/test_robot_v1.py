from dataclasses import asdict
import json
import os
from pathlib import Path
import subprocess

import pytest

from cap_agents.llm_provider import (FakeProvider, ModelSettings, ProviderResult,
                                    complete_deepseek, load_deepseek_config)
from cap_agents.robot_v1 import build_messages, extract_policy, run_episode
from simulate_lab.scene import create_scene, close_scene, snapshot


@pytest.fixture
def initial():
    scene = create_scene()
    try:
        return snapshot(scene)
    finally:
        close_scene(scene)


def test_prompt_contains_only_model_observation(initial):
    messages = build_messages('instruction', initial)
    observation = json.loads(messages[1]['content'])
    assert observation['instruction'] == 'instruction'
    assert [item['name'] for item in observation['observation']] == list(initial)
    assert all(set(item) == {'name', 'kind', 'position', 'movable', 'protected'}
               for item in observation['observation'])
    assert 'aabb' not in messages[1]['content']
    assert 'task_success' not in messages[1]['content']
    assert 'robot_v1-prompt-v0' in messages[0]['content']
    assert messages == build_messages('instruction', initial)


@pytest.mark.parametrize('text', ['', 'pick_place("red block", (0,0))',
    'Here is the policy:\n```python\nx = 1\n```', '```\nx = 1\n```',
    '```python\n\n```', '```python\nx = 1\n```\n```python\nx = 2\n```'])
def test_malformed_response_is_not_silently_fixed(text):
    with pytest.raises(ValueError):
        extract_policy(text)


def test_extract_preserves_source():
    text = '```python\n# original\nx = 0.1500\n```'
    assert extract_policy(text) == '# original\nx = 0.1500\n'
    # Syntax checks belong to common execution controls, not response extraction.
    assert extract_policy('```python\nx =\n```') == 'x =\n'


@pytest.mark.parametrize('fake,expected', [
    (FakeProvider('invalid response'), 'generation_error'),
    (FakeProvider(error={'kind': 'rate_limit', 'http_status': 429}), 'generation_error'),
    (FakeProvider('```python\nimport os\n```'), 'language_rejected'),
])
def test_failure_saved_without_retry_or_execution(tmp_path, monkeypatch, fake, expected):
    import cap_agents.robot_v1 as robot
    original = robot.execute_policy
    calls = []

    def execute(source, **kwargs):
        calls.append(source)
        return original(source, **kwargs)

    monkeypatch.setattr(robot, 'execute_policy', execute)
    directory, result = run_episode(fake, ModelSettings(), output=tmp_path)
    saved = json.loads((directory / 'episode.json').read_text())
    assert saved['status'] == expected
    assert fake.calls == 1
    assert len(calls) == (1 if expected == 'language_rejected' else 0)
    assert saved['generation']['text'] == fake.text
    assert saved['outcome'] is None
    assert result['candidate_source'] == saved['candidate_source']


def test_episode_saves_exact_single_input_and_response(tmp_path, monkeypatch):
    import cap_agents.robot_v1 as robot
    seen = []
    raw = '```python\npick_place("red block", (0.15, 0))\n```'

    def generate(messages, settings):
        assert json.loads((next(tmp_path.iterdir()) / 'episode.json').read_text())['messages'] == messages
        seen.append(messages)
        return ProviderResult(text=raw, reported_model='fixture', usage={'prompt_tokens': 17},
                              finish_reason='stop')

    def execute(source, *, expected_initial, event_sink):
        assert source == 'pick_place("red block", (0.15, 0))\n'
        assert expected_initial['red block']['position'] == tuple(json.loads(seen[0][1]['content'])['observation'][0]['position'])
        return dict(status='completed', outcome={'task_success': True})

    monkeypatch.setattr(robot, 'execute_policy', execute)
    directory, result = run_episode(generate, ModelSettings(), output=tmp_path)
    saved = json.loads((directory / 'episode.json').read_text())
    assert len(seen) == 1
    assert saved['messages'] == seen[0]
    assert saved['generation']['text'] == raw
    assert saved['generation']['usage'] == {'prompt_tokens': 17}
    assert saved['outcome']['task_success']
    assert result['status'] == 'completed'


def test_env_precedence_and_no_global_mutation(tmp_path, monkeypatch):
    path = tmp_path / '.env'
    path.write_text('DEEPSEEK_API_KEY="dummy-file"\nDEEPSEEK_MODEL=file-model\n'
                    'DEEPSEEK_BASE_URL=https://api.deepseek.com\n')
    monkeypatch.delenv('DEEPSEEK_API_KEY', raising=False)
    config = load_deepseek_config(path, {'DEEPSEEK_MODEL': 'env-model'})
    assert config['api_key'] == 'dummy-file'
    assert config['model'] == 'env-model'
    assert 'DEEPSEEK_API_KEY' not in os.environ
    with pytest.raises(ValueError):
        load_deepseek_config(path, {'DEEPSEEK_API_KEY': ''})
    with pytest.raises(ValueError):
        load_deepseek_config(path, {'DEEPSEEK_BASE_URL': 'https://example.com'})


class Response:
    def __init__(self, status=200, payload=None):
        self.status = status
        self.payload = payload if payload is not None else json.dumps(dict(
            model='reported-model', usage={'total_tokens': 23}, choices=[dict(
                finish_reason='stop', message={'content': '```python\nx = 1\n```'})])).encode()

    def read(self, maximum):
        return self.payload[:maximum]


class Connection:
    """No sockets; record exactly how many POST attempts were made."""
    def __init__(self, response=None, error=None):
        self.response = response or Response()
        self.error = error
        self.requests = []
        self.closed = False

    def request(self, *args):
        self.requests.append(args)
        if self.error:
            raise self.error

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


def install_connection(monkeypatch, connection):
    import cap_agents.llm_provider as provider
    monkeypatch.setattr(provider.http.client, 'HTTPSConnection', lambda *a, **k: connection)


def test_deepseek_request_and_metadata_without_network(monkeypatch):
    connection = Connection()
    install_connection(monkeypatch, connection)
    result = complete_deepseek([{'role': 'user', 'content': 'test'}], ModelSettings(), api_key='dummy-key')
    assert len(connection.requests) == 1
    method, path, data, headers = connection.requests[0]
    assert method == 'POST' and path == '/chat/completions'
    body = json.loads(data)
    assert body == dict(model='deepseek-flash', messages=[{'role': 'user', 'content': 'test'}],
                        temperature=0, max_tokens=1024, thinking={'type': 'disabled'}, stream=False)
    assert headers['Authorization'] == 'Bearer dummy-key'
    assert result.error is None
    assert result.reported_model == 'reported-model'
    assert result.usage == {'total_tokens': 23}
    assert result.elapsed_seconds >= 0
    assert result.raw_response is not None
    assert connection.closed
    assert 'dummy-key' not in json.dumps(asdict(result))


@pytest.mark.parametrize('status,kind', [(401, 'authentication'), (402, 'insufficient_balance'),
    (404, 'model_or_endpoint_unavailable'), (422, 'invalid_parameters'),
    (429, 'rate_limit'), (503, 'server_overloaded'), (302, 'http_error')])
def test_http_errors_never_retry_or_log_body(monkeypatch, status, kind):
    connection = Connection(Response(status, b'Authorization: Bearer dummy-key'))
    install_connection(monkeypatch, connection)
    result = complete_deepseek([], ModelSettings(), api_key='dummy-key')
    assert result.error == {'kind': kind, 'http_status': status}
    assert result.text is None and result.raw_response is None and result.usage is None
    assert result.attempts == len(connection.requests) == 1
    assert 'dummy-key' not in json.dumps(asdict(result))


@pytest.mark.parametrize('error,kind', [(TimeoutError('dummy-key'), 'timeout'),
                                      (OSError('dummy-key'), 'transport_error')])
def test_transport_errors_are_sanitized_and_single_attempt(monkeypatch, error, kind):
    connection = Connection(error=error)
    install_connection(monkeypatch, connection)
    result = complete_deepseek([], ModelSettings(), api_key='dummy-key')
    assert result.error == {'kind': kind}
    assert len(connection.requests) == 1
    assert result.text is None
    assert 'dummy-key' not in json.dumps(asdict(result))


@pytest.mark.parametrize('payload,kind', [
    (b'not json', 'invalid_response'),
    (b'{}', 'invalid_response'),
    (b'[]', 'invalid_response'),
    (b'{"usage":{"total_tokens":NaN}}', 'invalid_response'),
    (b'x' * (1024 * 1024 + 1), 'response_size_limit'),
    (b'{"choices":[{"finish_reason":"length","message":{"content":"partial"}}]}',
     'incomplete_generation'),
])
def test_invalid_or_incomplete_provider_response(monkeypatch, payload, kind):
    connection = Connection(Response(payload=payload))
    install_connection(monkeypatch, connection)
    result = complete_deepseek([], ModelSettings(), api_key='dummy-key')
    assert result.error['kind'] == kind
    assert len(connection.requests) == 1


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='requires Docker')
def test_full_fake_episode_offline(tmp_path, monkeypatch):
    import cap_agents.llm_provider as provider
    monkeypatch.setattr(provider, 'load_deepseek_config', lambda *a, **k: pytest.fail('credential access'))
    monkeypatch.setattr(provider.http.client, 'HTTPSConnection', lambda *a, **k: pytest.fail('network access'))
    fake = FakeProvider()
    directory, result = run_episode(fake, ModelSettings(), output=tmp_path)
    assert fake.calls == 1
    assert result['status'] == 'completed', result
    assert result['execution']['initial_state_matches']
    assert result['outcome']['task_success']
    assert result['execution']['container_cleanup_confirmed']
    saved = json.loads((directory / 'episode.json').read_text())
    assert saved['candidate_source'] == 'pick_place("red block", (0.15, 0.0))\n'
    assert saved['generation']['usage'] is None


def test_cli_requires_paid_opt_in_before_loading_credentials(tmp_path):
    result = subprocess.run([str(Path('.venv/bin/python')), '-m', 'experiments.run_robot_v1',
                             '--provider', 'deepseek', '--env-file', str(tmp_path / 'absent')],
                            capture_output=True, text=True, timeout=10)
    assert result.returncode == 2
    assert 'requires --allow-paid' in result.stderr
    assert 'invalid DeepSeek configuration' not in result.stderr


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='requires Docker')
def test_execution_refuses_changed_initial_scene(initial):
    from cap_agents.execution import execute_policy
    initial['red block']['position'] = (0, 0, 0.02)
    result = execute_policy('pick_place("red block", (0.15, 0))', expected_initial=initial)
    assert result['status'] == 'infrastructure_error'
    assert result['initial_state_matches'] is False
    assert result['trace'] == []
    assert result['container_cleanup_confirmed']
    assert result['simulator_cleanup_confirmed']
