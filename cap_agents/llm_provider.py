"""One DeepSeek transport attempt, plus an explicit offline fake."""
from dataclasses import dataclass
import http.client
import json
import math
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit


@dataclass(frozen=True)
class ModelSettings:
    model: str = 'deepseek-flash'
    temperature: float = 0.0
    max_tokens: int = 2048
    timeout_seconds: float = 60.0

    def __post_init__(self) -> None:
        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError('model must be nonempty')
        if (type(self.temperature) not in (int, float) or not math.isfinite(self.temperature)
                or not 0 <= self.temperature <= 2):
            raise ValueError('temperature must be within [0, 2]')
        if type(self.max_tokens) is not int or not 1 <= self.max_tokens <= 393216:
            raise ValueError('invalid max_tokens')
        if (type(self.timeout_seconds) not in (int, float)
                or not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0):
            raise ValueError('invalid timeout')


@dataclass
class ProviderResult:
    text: str | None = None
    reported_model: str | None = None
    usage: dict | None = None
    elapsed_seconds: float | None = None
    finish_reason: str | None = None
    raw_response: str | None = None
    error: dict | None = None
    attempts: int = 0
    endpoint: str | None = None
    redactions_applied: bool = False
    request: dict | None = None


def load_deepseek_config(path: Path, environment: dict | None = None) -> dict:
    """Read simple KEY=value lines; process environment wins, including blanks.

    No interpolation, export syntax, escapes, or inline comments. Only the
    three documented keys are used. Call only for an explicitly selected live run.
    Returned secrets must never enter episode records or worker arguments.
    """
    keys = ('DEEPSEEK_API_KEY', 'DEEPSEEK_MODEL', 'DEEPSEEK_BASE_URL')
    values = {}
    if path.exists():
        for number, raw in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
            line = raw.strip()
            if not line or line.startswith('#'):
                continue
            key, separator, value = line.partition('=')
            if not separator:
                raise ValueError(f'invalid env assignment at line {number}')
            key, value = key.strip(), value.strip()
            if key not in keys:
                continue
            if value.startswith(('"', "'")):
                if len(value) < 2 or value[-1] != value[0]:
                    raise ValueError(f'invalid env quotes at line {number}')
                value = value[1:-1]
            values[key] = value
    env = os.environ if environment is None else environment
    for key in keys:
        if key in env:
            values[key] = env[key]
    result = dict(api_key=values.get('DEEPSEEK_API_KEY', ''),
                  model=values.get('DEEPSEEK_MODEL', 'deepseek-flash'),
                  base_url=values.get('DEEPSEEK_BASE_URL', 'https://api.deepseek.com'))
    if not result['api_key'] or '\n' in result['api_key'] or '\r' in result['api_key']:
        raise ValueError('missing or invalid DEEPSEEK_API_KEY')
    validate_base_url(result['base_url'])
    ModelSettings(model=result['model'])
    return result


def validate_base_url(base_url: str) -> None:
    """Keep credentials on the official HTTPS endpoint; no redirects/proxies."""
    parsed = urlsplit(base_url)
    if (parsed.scheme != 'https' or parsed.netloc != 'api.deepseek.com'
            or parsed.path not in ('', '/') or parsed.query or parsed.fragment):
        raise ValueError('DEEPSEEK_BASE_URL must be the official HTTPS API base')


def _redact(value: object, api_key: str) -> object:
    if isinstance(value, str):
        value = value.replace(api_key, '[REDACTED]')
        return re.sub(r'(?i)authorization\s*:\s*bearer\s+[^\s"\\]+',
                      '[REDACTED_AUTHORIZATION]', value)
    if isinstance(value, list):
        return [_redact(item, api_key) for item in value]
    if isinstance(value, dict):
        return {_redact(key, api_key): _redact(item, api_key) for key, item in value.items()}
    return value


def complete_deepseek(messages: list[dict], settings: ModelSettings, *,
                      api_key: str, base_url: str = 'https://api.deepseek.com') -> ProviderResult:
    """Non-streaming POST, no redirects or automatic retries; socket timeout in s.

    Raw response bodies are retained (up to 1 MiB), including redacted HTTP
    failures. Headers, keys and transport exception text are never logged. Missing usage
    is None, not zero. Thinking is explicitly disabled in the request.
    """
    validate_base_url(base_url)
    if not api_key or '\n' in api_key or '\r' in api_key:
        raise ValueError('missing or invalid API key')
    result = ProviderResult(attempts=1, endpoint=base_url.rstrip('/') + '/chat/completions')
    started = time.monotonic()
    connection = http.client.HTTPSConnection('api.deepseek.com', timeout=settings.timeout_seconds)
    try:
        request = dict(model=settings.model, messages=messages,
                       temperature=settings.temperature, max_tokens=settings.max_tokens,
                       thinking={'type': 'disabled'}, stream=False)
        result.request = _redact(request, api_key)
        result.redactions_applied = result.request != request
        body = json.dumps(request, allow_nan=False)
        connection.request('POST', '/chat/completions', body.encode('utf-8'),
                           {'Content-Type': 'application/json', 'Authorization': 'Bearer ' + api_key})
        response = connection.getresponse()
        data = response.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            result.error = dict(kind='response_size_limit')
            return result
        raw = data.decode('utf-8')
        result.raw_response = _redact(raw, api_key)
        result.redactions_applied = result.redactions_applied or result.raw_response != raw
        if response.status != 200:
            kind = {400: 'invalid_request', 401: 'authentication', 402: 'insufficient_balance',
                    403: 'permission', 404: 'model_or_endpoint_unavailable',
                    422: 'invalid_parameters', 429: 'rate_limit', 500: 'server_error',
                    503: 'server_overloaded'}.get(response.status, 'http_error')
            result.error = dict(kind=kind, http_status=response.status)
            return result
        payload = json.loads(raw)
        # Python's decoder accepts NaN/Infinity, which are not valid API JSON.
        json.dumps(payload, allow_nan=False)
        sanitized = _redact(payload, api_key)
        if sanitized != payload:
            result.redactions_applied = True
            result.raw_response = json.dumps(sanitized, ensure_ascii=False, allow_nan=False)
        payload = sanitized
        model = payload.get('model')
        usage = payload.get('usage')
        result.reported_model = model if isinstance(model, str) else None
        result.usage = usage if isinstance(usage, dict) else None
        choices = payload['choices']
        if not isinstance(choices, list) or len(choices) != 1:
            raise ValueError('expected one choice')
        choice = choices[0]
        result.finish_reason = choice['finish_reason']
        content = choice['message']['content']
        if not isinstance(content, str) or choice['message'].get('tool_calls'):
            raise ValueError('expected text without tool calls')
        result.text = content
        if result.finish_reason != 'stop':
            result.error = dict(kind='incomplete_generation', finish_reason=result.finish_reason)
    except TimeoutError:
        result.error = dict(kind='timeout')
    except (OSError, http.client.HTTPException):
        result.error = dict(kind='transport_error')
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        result.error = dict(kind='invalid_response')
    finally:
        connection.close()
        result.elapsed_seconds = time.monotonic() - started
    return result


class FakeProvider:
    """Recorded response with a call counter; never loads credentials or transport."""

    def __init__(self, text: str = '```python\npick_place("red block", (0.15, 0.0))\n```', *,
                 error: dict | None = None) -> None:
        self.text = text
        self.error = error
        self.calls = 0

    def __call__(self, messages: list[dict], settings: ModelSettings) -> ProviderResult:
        self.calls += 1
        return ProviderResult(text=self.text, reported_model='offline-fake-v0',
                              finish_reason='stop', error=self.error,
                              attempts=0)
