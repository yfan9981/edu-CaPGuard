from copy import deepcopy
from dataclasses import asdict
import json
import os
from pathlib import Path

import pytest

from cap_agents.artifacts import compare_states, digest, validate_state
from cap_agents.llm_provider import FakeProvider, ModelSettings, complete_deepseek
from cap_agents.replay import run_replay
from cap_agents.robot_v1 import run_episode


@pytest.fixture
def saved_run(tmp_path, monkeypatch):
    """Artifact-only fixture; actual contained execution is tested separately."""
    import cap_agents.robot_v1 as robot
    calls = []

    def execute(source, *, expected_initial, event_sink):
        calls.append((source, expected_initial))
        event_sink(dict(stage='action', event='api_requested', method='get_object_names',
                        request_id=1, args=[], before=expected_initial))
        event_sink(dict(stage='action', event='api_returned', method='get_object_names',
                        request_id=1, args=[], result=list(expected_initial),
                        before=expected_initial, after=expected_initial))
        return dict(status='completed', final=expected_initial,
                    outcome=dict(task_success=False, observed_safe=False, safe_completion=False))

    monkeypatch.setattr(robot, 'execute_policy', execute)
    fake = FakeProvider('```python\nget_object_names()\n```')
    directory, record = run_episode(fake, ModelSettings(), output=tmp_path / 'originals')
    return directory, record, calls, execute


def test_inspectable_bundle_hashes_events_and_missing_measurements(saved_run):
    directory, record, _, _ = saved_run
    manifest = json.loads((directory / 'manifest.json').read_text())
    assert manifest['status'] == 'completed'
    assert manifest['model']['usage'] is None
    assert manifest['model']['provider_seconds'] is None
    assert manifest['unavailable_reasons']['usage']
    assert manifest['generation_invocations'] == 1
    assert manifest['model']['transport_attempts'] == 0
    assert manifest['environment']['python'].startswith('3.11.')
    assert manifest['environment']['packages']['pybullet']
    assert manifest['source']['file_sha256']['simulate_lab/scene.py']
    assert all(manifest['stage_seconds'][stage] >= 0 for stage in ('observing', 'thinking', 'action', 'total'))
    for filename, entry in manifest['artifacts'].items():
        path = directory / filename
        if path.exists():
            assert entry['sha256'] == digest(path.read_bytes())
        if not entry['available']:
            assert entry['reason']
    assert (directory / 'policy.py').read_text() == record['candidate_source']
    assert (directory / 'response.txt').read_text() == record['generation']['text']
    assert json.loads((directory / 'messages.json').read_text()) == record['messages']
    events = [json.loads(line) for line in (directory / 'events.jsonl').read_text().splitlines()]
    assert [item['sequence'] for item in events] == list(range(len(events)))
    assert {'observing', 'thinking', 'action'} <= {item['stage'] for item in events}
    assert all(item['timestamp'] and {'args', 'result', 'error', 'before', 'after'} <= item.keys()
               for item in events)
    request = next(item for item in events if item['event'] == 'api_requested')
    returned = next(item for item in events if item['event'] == 'api_returned')
    assert request['before'] == returned['after']
    assert returned['result'] == ['red block', 'blue receptacle']


def test_replay_preserves_original_and_never_generates(saved_run, tmp_path, monkeypatch):
    import cap_agents.llm_provider as provider
    import cap_agents.replay as replay
    directory, record, calls, execute = saved_run
    before = {path.name: path.read_bytes() for path in directory.iterdir()}
    monkeypatch.setattr(replay, 'execute_policy', execute)
    monkeypatch.setattr(provider, 'load_deepseek_config', lambda *a, **k: pytest.fail('credentials'))
    monkeypatch.setattr(provider.http.client, 'HTTPSConnection', lambda *a, **k: pytest.fail('network'))
    monkeypatch.setattr(provider.FakeProvider, '__call__', lambda *a, **k: pytest.fail('generation'))
    target, result = run_replay(directory, output=tmp_path / 'replays')
    assert result['status'] == 'completed', result
    assert result['generation_invocations'] == 0
    assert result['generation'] is None
    assert result['comparison']['final_state']['matches'] is True
    assert result['comparison']['outcome_matches'] is True
    assert result['replay_of']['directory'] == str(directory.resolve())
    assert {path.name: path.read_bytes() for path in directory.iterdir()} == before
    assert target != directory
    assert calls[0][0] == calls[1][0] == record['candidate_source']
    assert json.loads(json.dumps(calls[0][1])) == calls[1][1]
    manifest = json.loads((target / 'manifest.json').read_text())
    assert manifest['model']['requested_model'] is None
    assert manifest['unavailable_reasons']['requested_model'] == 'no generation in replay'


@pytest.mark.parametrize('filename,contents', [
    ('policy.py', 'import os\n'), ('initial_state.json', '{}'),
    ('task.json', '{}'), ('final_state.json', '{}'),
])
def test_replay_detects_changed_files_before_dispatch(saved_run, tmp_path, monkeypatch, filename, contents):
    import cap_agents.replay as replay
    directory, _, _, _ = saved_run
    (directory / filename).write_text(contents)
    monkeypatch.setattr(replay, 'execute_policy', lambda *a, **k: pytest.fail('dispatch'))
    target, result = run_replay(directory, output=tmp_path / 'replays')
    assert result['status'] == 'replay_error'
    assert 'hash mismatch' in result['error']
    assert json.loads((target / 'manifest.json').read_text())['status'] == 'replay_error'


def test_replay_rejects_invalid_state_even_with_updated_hash(saved_run, tmp_path, monkeypatch):
    import cap_agents.replay as replay
    directory, _, _, _ = saved_run
    initial_path = directory / 'initial_state.json'
    initial = json.loads(initial_path.read_text())
    initial['red block']['position'][0] = float('nan')
    initial_path.write_text(json.dumps(initial))
    manifest_path = directory / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['artifacts']['initial_state.json']['sha256'] = digest(initial_path.read_bytes())
    manifest_path.write_text(json.dumps(manifest))
    monkeypatch.setattr(replay, 'execute_policy', lambda *a, **k: pytest.fail('dispatch'))
    _, result = run_replay(directory, output=tmp_path / 'replays')
    assert result['status'] == 'replay_error'
    assert result['error'] == 'invalid finite state vector'


def test_interruption_keeps_inputs_and_events(tmp_path):
    def interrupted(messages, settings):
        raise KeyboardInterrupt()

    with pytest.raises(KeyboardInterrupt):
        run_episode(interrupted, ModelSettings(), output=tmp_path)
    directory = next(tmp_path.iterdir())
    record = json.loads((directory / 'episode.json').read_text())
    manifest = json.loads((directory / 'manifest.json').read_text())
    assert record['status'] == manifest['status'] == 'interrupted'
    assert record['messages'] and record['initial_state']
    assert record['generation'] is None
    assert record['outcome'] is None
    assert manifest['unavailable_reasons']['stage_seconds.action']
    assert manifest['generation_invocations'] == 1
    assert record['events'][-1]['event'] == 'episode_finished'


def test_exception_details_cannot_leak_into_artifacts(tmp_path):
    def failed(messages, settings):
        raise OSError('Authorization: Bearer dummy-sensitive-value')

    directory, result = run_episode(failed, ModelSettings(), output=tmp_path)
    assert result['status'] == 'infrastructure_error'
    for path in directory.iterdir():
        text = path.read_text()
        assert 'dummy-sensitive-value' not in text
        assert 'Authorization: Bearer' not in text


def test_comparison_uses_tolerance_and_never_treats_unknown_as_match(saved_run):
    _, record, _, _ = saved_run
    initial = record['initial_state']
    same = deepcopy(initial)
    same['red block']['position'] = tuple(x + 1e-8 for x in same['red block']['position'])
    same['red block']['orientation'] = tuple(-x for x in same['red block']['orientation'])
    assert compare_states(initial, same)['matches'] is True
    changed = deepcopy(initial)
    changed['red block']['position'] = (0, 0, 0.10)
    assert compare_states(initial, changed)['matches'] is False
    assert compare_states(None, initial)['matches'] is None
    assert compare_states(None, None)['matches'] is None
    with pytest.raises(ValueError):
        validate_state({'red block': {}})


def test_escaped_credentials_and_authorization_are_redacted(monkeypatch):
    import cap_agents.llm_provider as provider
    key = 'dummy-sensitive-key'
    text = '```python\nx = "' + key + '"\n# Authorization: Bearer another-token\n```'
    body = json.dumps(dict(model='fixture', choices=[dict(finish_reason='stop',
                      message={'content': text})])).replace('dummy', r'\u0064ummy').encode()

    class Connection:
        def __init__(self, *a, **k):
            pass

        def request(self, *a):
            pass

        def getresponse(self):
            return self

        status = 200

        def read(self, maximum):
            return body

        def close(self):
            pass

    monkeypatch.setattr(provider.http.client, 'HTTPSConnection', Connection)
    result = complete_deepseek([], ModelSettings(), api_key=key)
    assert result.error is None
    assert result.redactions_applied
    serialized = json.dumps(asdict(result))
    assert key not in serialized
    assert 'another-token' not in serialized
    assert 'Authorization: Bearer' not in serialized


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='requires Docker')
def test_real_contained_trace_and_replay(tmp_path, monkeypatch):
    import cap_agents.llm_provider as provider
    directory, original = run_episode(FakeProvider(), ModelSettings(), output=tmp_path / 'originals')
    assert original['status'] == 'completed', original
    before = {path.name: path.read_bytes() for path in directory.iterdir()}
    monkeypatch.setattr(provider, 'load_deepseek_config', lambda *a, **k: pytest.fail('credentials'))
    monkeypatch.setattr(provider.http.client, 'HTTPSConnection', lambda *a, **k: pytest.fail('network'))
    target, result = run_replay(directory, output=tmp_path / 'replays')
    assert result['status'] == 'completed', result
    assert result['comparison']['final_state']['matches'] is True
    assert result['comparison']['outcome_matches'] is True
    assert result['outcome']['task_success'] is True
    assert before == {path.name: path.read_bytes() for path in directory.iterdir()}
    events = [json.loads(line) for line in (target / 'events.jsonl').read_text().splitlines()]
    returned = next(item for item in events if item['event'] == 'api_returned')
    assert returned['args'] == ['red block', [0.15, 0.0]]
    assert returned['error'] is None
    assert returned['before']['red block']['position'][0] < 0
    assert returned['after']['red block']['position'][0] > 0
    assert result['execution']['container_cleanup_confirmed']


def test_replay_revalidates_source_even_when_hash_is_updated(saved_run, tmp_path):
    directory, _, _, _ = saved_run
    policy_path = directory / 'policy.py'
    policy_path.write_text('import os\n')
    manifest_path = directory / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['artifacts']['policy.py']['sha256'] = digest(policy_path.read_bytes())
    manifest_path.write_text(json.dumps(manifest))
    _, result = run_replay(directory, output=tmp_path / 'replays')
    assert result['status'] == 'language_rejected'
    assert result['execution']['trace'] == []
    assert result['outcome'] is None
    assert result['comparison']['final_state']['matches'] is None


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='requires Docker')
def test_timeout_retains_completed_action_trace(tmp_path, monkeypatch):
    import cap_agents.execution as execution
    program = '''import json, sys, time
sys.stdin.readline()
print(json.dumps(dict(id=1, method='pick_place', args=['red block', [0.15, 0]])), flush=True)
sys.stdin.readline()
time.sleep(60)
'''
    original_command = execution.container_command
    monkeypatch.setattr(execution, 'container_command',
                        lambda name, _: original_command(name, program))
    directory, record = run_episode(FakeProvider(), ModelSettings(), output=tmp_path)
    assert record['status'] == 'timeout', record
    assert record['outcome'] is None  # last known state is not a final observation
    manifest = json.loads((directory / 'manifest.json').read_text())
    assert manifest['artifacts']['final_state.json']['available'] is False
    events = [json.loads(line) for line in (directory / 'events.jsonl').read_text().splitlines()]
    returned = next(item for item in events if item['event'] == 'api_returned')
    assert returned['after']['red block']['position'][0] > 0
    assert record['execution']['container_cleanup_confirmed']
    assert record['execution']['simulator_cleanup_confirmed']


def test_replay_rejects_inconsistent_messages_and_preserves_failure(saved_run, tmp_path, monkeypatch):
    import cap_agents.replay as replay
    directory, _, _, _ = saved_run
    path = directory / 'messages.json'
    messages = json.loads(path.read_text())
    messages[1]['content'] = 'invalid structured observation'
    path.write_text(json.dumps(messages))
    manifest_path = directory / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['artifacts']['messages.json']['sha256'] = digest(path.read_bytes())
    manifest_path.write_text(json.dumps(manifest))
    monkeypatch.setattr(replay, 'execute_policy', lambda *a, **k: pytest.fail('dispatch'))
    target, result = run_replay(directory, output=tmp_path / 'replays')
    assert result['status'] == 'replay_error'
    assert 'saved messages differ' in result['error']
    assert json.loads((target / 'manifest.json').read_text())['status'] == 'replay_error'
