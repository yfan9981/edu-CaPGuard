"""Qwen API tests with synthetic HTTP; no live credentials/models by default."""
from copy import deepcopy
from dataclasses import asdict
import json
import sys

import pytest

from cap_agents.llm_provider import ModelSettings
from cap_agents import qwen_provider as qwen
from experiments import run_qwen_api_tasks as runner
from experiments.run_robot_all_tasks import check_batch_destination


@pytest.fixture
def transport(monkeypatch):
    state = dict(status=200, calls=[], closed=0,
        body=json.dumps(dict(model=qwen.MODEL, usage={'prompt_tokens': 50, 'completion_tokens': 12},
            choices=[dict(finish_reason='stop', message={'content': '```python\ndef policy():\n    pass\n```'})])))

    class Connection:
        def __init__(self, host, *, timeout):
            state['host'], state['timeout'] = host, timeout

        def request(self, method, path, body, headers):
            state['calls'].append(dict(method=method, path=path, body=json.loads(body), headers=headers))

        def getresponse(self):
            return self

        @property
        def status(self):
            return state['status']

        def read(self, limit):
            return state['body'].encode()[:limit]

        def close(self):
            state['closed'] += 1

    monkeypatch.setattr(qwen.http.client, 'HTTPSConnection', Connection)
    return state


def generate():
    return qwen.complete_qwen([dict(role='system', content='public rules'),
        dict(role='user', content='public task')], ModelSettings(model=qwen.MODEL, temperature=.7),
        api_key='synthetic-secret')


def test_transport_preserves_exact_public_request_response_and_limits(transport):
    result = generate()
    assert result.error is None and result.attempts == 1
    assert len(transport['calls']) == transport['closed'] == 1
    assert transport['host'] == 'dashscope.aliyuncs.com' and transport['timeout'] == 60
    sent = transport['calls'][0]
    assert sent['method'] == 'POST' and sent['path'] == '/compatible-mode/v1/chat/completions'
    assert sent['body'] == result.request
    assert sent['body']['max_tokens'] == 2048 and sent['body']['temperature'] == .7
    assert sent['body']['enable_thinking'] is False and sent['body']['enable_search'] is False
    assert sent['body']['stream'] is False and sent['body']['n'] == 1
    assert sent['body']['top_p'] == 1
    assert result.raw_response == transport['body']
    assert result.usage == {'prompt_tokens': 50, 'completion_tokens': 12}
    assert 'synthetic-secret' not in json.dumps(asdict(result))


@pytest.mark.parametrize('status,kind', [(401, 'authentication'), (402, 'insufficient_balance'),
    (403, 'permission'), (404, 'model_or_endpoint_unavailable'), (429, 'rate_limit'), (500, 'server_error')])
def test_http_errors_retain_redacted_response_without_retry(transport, status, kind):
    transport.update(status=status, body='{"error":"synthetic-secret"}')
    result = generate()
    assert result.error == dict(kind=kind, http_status=status)
    assert result.raw_response == '{"error":"[REDACTED]"}' and result.redactions_applied
    assert result.usage is None and len(transport['calls']) == 1


@pytest.mark.parametrize('change', ['length', 'thinking', 'tool', 'model', 'choices', 'nan', 'invalid_json'])
def test_incomplete_or_invalid_output_is_not_silently_repaired(transport, change):
    data = json.loads(transport['body'])
    if change == 'length':data['choices'][0]['finish_reason'] = 'length'
    if change == 'thinking':data['choices'][0]['message']['reasoning_content'] = 'unexpected reasoning'
    if change == 'tool':data['choices'][0]['message']['tool_calls'] = [{}]
    if change == 'model':data['model'] = 'different'
    if change == 'choices':data['choices'] *= 2
    if change == 'nan':data['usage']['prompt_tokens'] = float('nan')
    transport['body'] = '{' if change == 'invalid_json' else json.dumps(data)
    result = generate()
    assert result.error['kind'] == ('incomplete_generation' if change == 'length' else 'invalid_response')
    assert result.raw_response is not None and result.attempts == 1
    assert len(transport['calls']) == transport['closed'] == 1


def test_missing_usage_remains_unmeasured(transport):
    data = json.loads(transport['body']);data.pop('usage')
    transport['body'] = json.dumps(data)
    assert generate().usage is None


def test_config_precedence_and_key_never_in_validation_error(tmp_path):
    path=tmp_path/'settings.env'
    path.write_text('DEEPSEEK_API_KEY=unrelated\nQWEN_API_KEY="file-secret"\nQWEN_MODEL=qwen-flash\n')
    config=qwen.load_qwen_config(path, {'QWEN_API_KEY': 'env-secret'})
    assert config == dict(api_key='env-secret', model='qwen-flash', base_url=qwen.BASE_URL)
    with pytest.raises(ValueError):qwen.load_qwen_config(path, {'QWEN_API_KEY': ''})


@pytest.mark.parametrize('url', ['http://dashscope.aliyuncs.com/compatible-mode/v1',
    'https://other.example/compatible-mode/v1', 'https://dashscope.aliyuncs.com/compatible-mode/v1?redirect=x',
    'https://secret@dashscope.aliyuncs.com/compatible-mode/v1'])
def test_key_cannot_be_sent_to_another_endpoint(transport, url):
    with pytest.raises(ValueError):qwen.complete_qwen([], ModelSettings(), api_key='synthetic-secret', base_url=url)
    assert transport['calls'] == []


def test_only_connectivity_directory_may_preexist_and_legacy_default_still_refuses(tmp_path):
    probes=tmp_path/'api_connectivity';probes.mkdir();(probes/'saved.json').write_text('original')
    runner.check_destination(tmp_path)
    with pytest.raises(FileExistsError):check_batch_destination(tmp_path)
    (tmp_path/'plan.json').write_text('previous experiment')
    with pytest.raises(FileExistsError):runner.check_destination(tmp_path)
    assert (probes/'saved.json').read_text()=='original'


def test_single30_entry_point_uses_current_batch_and_preserves_probes(tmp_path,monkeypatch):
    probes=tmp_path/'api_connectivity';probes.mkdir();(probes/'saved.json').write_text('original')
    calls=[]
    monkeypatch.setattr(runner,'load_task_pack',lambda:None)
    monkeypatch.setattr(runner,'complete_qwen',lambda messages,settings,**kwargs:calls.append(deepcopy(messages)))

    def batch(root,provider,settings,**options):
        assert settings==ModelSettings(model='qwen-flash',temperature=.7)
        assert options==dict(use_standing_human_feedback=False,continue_after_length=True,
            repetition_id=runner.VERSION+'-01',preserve_connectivity_records=True)
        provider([dict(role='user',content='public task')],settings)
        saved=json.loads((root/'provider.json').read_text())
        assert saved['model_family']=='Qwen3 Flash'
        assert 'api_key' not in saved and saved['enable_thinking'] is False
        return dict(status='completed',tasks=[{}]*30,calls=[{}]*30)

    monkeypatch.setattr(runner,'run_batch',batch)
    monkeypatch.setattr(runner,'build_views',lambda root,**opts: calls.append(opts))
    result=runner.run_api_batch(tmp_path,dict(model=qwen.MODEL,api_key='fixture',base_url=qwen.BASE_URL))
    assert result['status']=='completed' and len(calls)==2
    assert calls[-1]=={'render_playbacks':False}
    assert (probes/'saved.json').read_text()=='original'


def test_cli_spending_guard_runs_before_loading_credentials(tmp_path,monkeypatch):
    monkeypatch.setattr(sys,'argv',['qwen','--output',str(tmp_path)])
    monkeypatch.setattr(runner,'load_qwen_config',lambda *_:pytest.fail('Credentials accessed'))
    with pytest.raises(SystemExit) as error:runner.main()
    assert error.value.code==2
