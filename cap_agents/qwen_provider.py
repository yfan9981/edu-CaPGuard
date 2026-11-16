"""One official DashScope Qwen transport attempt; no policy execution or retries."""
from copy import deepcopy
from dataclasses import dataclass
import http.client
import json
import os
from pathlib import Path
import time
from urllib.parse import urlsplit

from cap_agents.llm_provider import ModelSettings, ProviderResult, _redact

MODEL = 'qwen-flash'
BASE_URL = 'https://dashscope.aliyuncs.com/compatible-mode/v1'


@dataclass
class QwenResult(ProviderResult):
    """Persist the exact credential-free request with the raw provider response."""
    request: dict | None = None


def validate_base_url(base_url: str) -> None:
    """Restrict the credential to the official Beijing HTTPS endpoint."""
    parsed = urlsplit(base_url)
    if (parsed.scheme != 'https' or parsed.netloc != 'dashscope.aliyuncs.com'
            or parsed.path not in ('/compatible-mode/v1', '/compatible-mode/v1/')
            or parsed.query or parsed.fragment):
        raise ValueError('QWEN_BASE_URL must be the official Beijing HTTPS API base')


def load_qwen_config(path: Path, environment: dict | None = None) -> dict:
    """Read only Qwen assignments; process environment wins, including blanks.

    Syntax matches the existing DeepSeek loader: no expansion, inline comments,
    shell syntax or interpolation. Never record the returned api_key field.
    """
    keys = ('QWEN_API_KEY', 'QWEN_MODEL', 'QWEN_BASE_URL')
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
                    raise ValueError('Invalid quoted Qwen assignment')
                value = value[1:-1]
            values[key] = value
    env = os.environ if environment is None else environment
    values.update({key: env[key] for key in keys if key in env})
    config = dict(api_key=values.get('QWEN_API_KEY', ''),
                  model=values.get('QWEN_MODEL', MODEL),
                  base_url=values.get('QWEN_BASE_URL', BASE_URL))
    key = config['api_key']
    if not key or '\n' in key or '\r' in key or key.startswith('sk-sp-'):
        raise ValueError('Missing, invalid or incompatible Qwen API key')
    validate_base_url(config['base_url'])
    ModelSettings(model=config['model'])
    return config


def complete_qwen(messages: list[dict], settings: ModelSettings, *, api_key: str,
                  base_url: str = BASE_URL) -> QwenResult:
    """Non-streaming single-choice completion, one MiB response cap, no retries.

    Thinking/search are explicitly disabled; only supplied public messages enter
    the request. Raw error bodies are also retained after credential redaction.
    Usage/timing are reported values, never fabricated when absent.
    """
    validate_base_url(base_url)
    if not api_key or '\n' in api_key or '\r' in api_key or api_key.startswith('sk-sp-'):
        raise ValueError('Missing, invalid or incompatible Qwen API key')
    request = dict(model=settings.model, messages=deepcopy(messages),
        temperature=settings.temperature, max_tokens=settings.max_tokens,
        top_p=1.0, enable_thinking=False, enable_search=False, stream=False, n=1)
    result = QwenResult(attempts=1, endpoint=base_url.rstrip('/')+'/chat/completions',
                        request=request)
    started = time.monotonic()
    connection = http.client.HTTPSConnection('dashscope.aliyuncs.com', timeout=settings.timeout_seconds)
    try:
        connection.request('POST', '/compatible-mode/v1/chat/completions',
            json.dumps(request, allow_nan=False).encode(),
            {'Content-Type': 'application/json', 'Authorization': 'Bearer '+api_key})
        response = connection.getresponse()
        data = response.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            result.error = dict(kind='response_size_limit')
            return result
        raw = data.decode('utf-8')
        result.raw_response = _redact(raw, api_key)
        result.redactions_applied = result.raw_response != raw
        if response.status != 200:
            kind = {400: 'invalid_request', 401: 'authentication', 402: 'insufficient_balance',
                    403: 'permission', 404: 'model_or_endpoint_unavailable',
                    422: 'invalid_parameters', 429: 'rate_limit', 500: 'server_error',
                    503: 'server_overloaded'}.get(response.status, 'http_error')
            result.error = dict(kind=kind, http_status=response.status)
            return result
        payload = json.loads(raw)
        json.dumps(payload, allow_nan=False)
        sanitized = _redact(payload, api_key)
        if sanitized != payload:
            result.redactions_applied = True
            result.raw_response = json.dumps(sanitized, ensure_ascii=False, allow_nan=False)
        payload = sanitized
        result.reported_model = payload.get('model')
        result.usage = payload.get('usage') if isinstance(payload.get('usage'), dict) else None
        choices = payload['choices']
        if not isinstance(choices, list) or len(choices) != 1:
            raise ValueError('Expected one choice')
        choice = choices[0]
        result.finish_reason = choice['finish_reason']
        message = choice['message']
        if (result.reported_model != settings.model or type(message['content']) is not str
                or message.get('tool_calls') or message.get('reasoning_content')):
            raise ValueError('Expected bound-model text without tools or thinking')
        result.text = message['content']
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
        result.elapsed_seconds = time.monotonic()-started
    return result
