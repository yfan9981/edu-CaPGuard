from dataclasses import asdict
import json
import os

import pytest

from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.robot_v1 import extract_policy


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


