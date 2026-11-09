"""Model-free physical artifact, reporting and replay checks."""
from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from cap_agents.artifacts import digest
from cap_agents.llm_provider import FakeProvider, ModelSettings
from cap_agents.physical_artifacts import build_messages, regenerate_summary
from cap_agents.physical_episode import load_reference, run_episode, run_replay

SOURCE = 'def policy():\n    inspect("ball")\ndef inspect(name):\n    value = get_object_position(name)\n'
TEXT = '```python\n' + SOURCE + '```'


def state():
    return dict(ball_pose=[[.4, -.15, .021], [0, 0, 0, 1]],
                ball_velocity=[[0, 0, 0], [0, 0, 0]],
                joints=[[0, 0, [0] * 6, 0] for _ in range(9)])


@pytest.fixture
def offline(monkeypatch):
    import cap_agents.physical_episode as episode
    calls = []
    monkeypatch.setattr(episode, 'observe_physical', lambda sink, version=2: dict(initial=state(), physical_metadata={'fixture': True}))

    def execute(source, *, expected_initial, expected_metadata, event_sink, version=2):
        calls.append((source, deepcopy(expected_initial), deepcopy(expected_metadata)))
        event_sink(dict(stage='action', event='helper_enter', call_id=1, parent_call_id=None, name='policy', args=[], step=120))
        event_sink(dict(stage='action', event='api_requested', request_id=1, method='get_object_position', args=['ball'], parent_call_id=2, start_step=120))
        event_sink(dict(stage='action', event='api_returned', request_id=1, method='get_object_position', args=['ball'], result=[.4, -.15, .021], error=None, parent_call_id=2, end_step=120))
        return dict(status='completed', final=state(), steps=240,
                    outcome={'task_success': True, 'observed_safety': False})

    monkeypatch.setattr(episode, 'execute_physical_policy', execute)
    return calls


def test_summary_and_replay_reuse_exact_inputs_without_provider_or_credentials(tmp_path, offline, monkeypatch):
    import cap_agents.llm_provider as provider_module

    provider = FakeProvider(TEXT)
    original, record = run_episode(provider, ModelSettings(), output=tmp_path)
    assert provider.calls == record['generation_invocations'] == 1
    report = (original / 'summary.md').read_text()
    assert 'Independent task success: True' in report
    assert 'Observed safety: False' in report
    assert 'get_object_position' in report and 'steps 120–120' in report
    assert '## Proposed strategy' in report
    assert 'private reasoning' in report
    assert '[physics]' not in report and 'Usage:' not in report
    monkeypatch.setattr(provider_module, 'load_deepseek_config', lambda *a, **k: pytest.fail('credentials read'))
    monkeypatch.setattr(provider_module, 'complete_deepseek', lambda *a, **k: pytest.fail('model call'))
    directory, replay = run_replay(original, output=tmp_path)
    assert replay['generation_invocations'] == 0
    assert all(replay['comparison'][key] is True for key in ('final_state_matches', 'status_matches', 'outcome_matches'))
    assert offline[0] == offline[1]
    assert record['messages'] == replay['messages'] == build_messages(record['initial_state'])
    assert provider.calls == 1
    assert directory != original


def test_generation_error_preserved_and_no_execution(tmp_path, offline):
    provider = FakeProvider(TEXT, error={'kind': 'injected'})
    directory, record = run_episode(provider, ModelSettings(), output=tmp_path)
    assert record['status'] == 'generation_error'
    assert not offline
    assert (directory / 'response.txt').read_text() == TEXT
    report = (directory / 'summary.md').read_text()
    assert 'No API dispatch recorded' in report
    assert 'Independent task success: unknown' in report
    assert (directory / 'outcome.json').read_text().strip() == 'null'


def test_interrupted_events_can_regenerate_partial_report(tmp_path, offline, monkeypatch):
    import cap_agents.physical_episode as episode

    def interrupt(source, *, event_sink, **kwargs):
        event_sink(dict(stage='action', event='api_requested', request_id=1,
                        method='move_tcp', args=[[.4, 0, .2]], parent_call_id=1, start_step=120))
        raise KeyboardInterrupt

    monkeypatch.setattr(episode, 'execute_physical_policy', interrupt)
    with pytest.raises(KeyboardInterrupt):
        run_episode(FakeProvider(TEXT), ModelSettings(), output=tmp_path)
    directory = next(tmp_path.iterdir())
    record = json.loads((directory / 'episode.json').read_text())
    assert record['status'] == 'interrupted'
    # Simulate a killed writer's partial final line, after already flushed facts.
    with (directory / 'events.jsonl').open('a') as stream:
        stream.write('{"unfinished"')
    regenerate_summary(directory)
    report = (directory / 'summary.md').read_text()
    assert 'partial / interrupted' in report
    assert 'no completed response recorded' in report
    assert 'Independent task success: unknown' in report
    manifest = json.loads((directory / 'manifest.json').read_text())
    assert manifest['artifacts']['summary.md']['sha256'] == digest((directory / 'summary.md').read_bytes())


def test_report_does_not_claim_unused_helper_ran(tmp_path, offline):
    directory, record = run_episode(FakeProvider(TEXT), ModelSettings(), output=tmp_path)
    report = (directory / 'summary.md').read_text()
    assert 'Definitions in source: policy, inspect' in report
    assert 'Observed helper entries: 1' in report
    assert 'inspect ran' not in report


@pytest.mark.parametrize('field', ['source', 'initial', 'messages', 'controls', 'task', 'physical_metadata'])
def test_replay_rejects_corrupt_inputs_before_execution(tmp_path, offline, field):
    original, _ = run_episode(FakeProvider(TEXT), ModelSettings(), output=tmp_path)
    path = original / 'replay_inputs.json'
    inputs = json.loads(path.read_text())
    inputs[field] = None
    path.write_text(json.dumps(inputs))
    _, record = run_replay(original, output=tmp_path)
    assert record['status'] == 'replay_error'
    assert len(offline) == 1


def test_replay_rejects_rehashed_prompt_history(tmp_path, offline):
    original, _ = run_episode(FakeProvider(TEXT), ModelSettings(), output=tmp_path)
    path = original / 'replay_inputs.json'
    inputs = json.loads(path.read_text())
    inputs['messages'].append({'role': 'assistant', 'content': 'old helpers'})
    path.write_text(json.dumps(inputs))
    manifest_path = original / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['artifacts']['replay_inputs.json']['sha256'] = digest(path.read_bytes())
    manifest_path.write_text(json.dumps(manifest))
    _, record = run_replay(original, output=tmp_path)
    assert record['status'] == 'replay_error'
    assert len(offline) == 1


def test_independent_episodes_have_no_helper_history(tmp_path, offline):
    first, a = run_episode(FakeProvider(TEXT), ModelSettings(), output=tmp_path)
    second, b = run_episode(FakeProvider('```python\ndef policy():\n    return\n```'), ModelSettings(), output=tmp_path)
    assert first != second
    assert a['messages'] == b['messages']
    assert len(b['messages']) == 2
    assert 'def inspect' not in json.dumps(b['messages'])
    assert 'def inspect' not in b['candidate_source']


DOCKER = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='requires explicit Docker tests')


@DOCKER
def test_actual_fake_physical_failure_and_replay(tmp_path):
    text = Path('experiments/examples/physical_approach_response.txt').read_text()
    provider = FakeProvider(text)
    original, record = run_episode(provider, ModelSettings(), output=tmp_path)
    assert record['status'] == 'runtime_error', record
    assert provider.calls == 1
    assert len(record['execution']['helper_trace']) >= 6
    assert all('parent_call_id' in item for item in record['execution']['trace'])
    directory, replay = run_replay(original, output=tmp_path)
    assert replay['status'] == 'runtime_error', replay
    assert all(replay['comparison'][key] is True for key in ('final_state_matches', 'status_matches', 'outcome_matches'))
    assert replay['generation_invocations'] == 0
    assert 'Grasp failed' in (original / 'summary.md').read_text()
    assert (directory / 'physics.jsonl').stat().st_size > 0


def test_rejected_source_has_proposed_calls_but_no_invented_execution():
    from cap_agents.physical_artifacts import summary

    record = dict(run_id='rejected', status='language_rejected', generation={}, events=[],
                  candidate_source='def policy():\n    position = get_object_position("ball")\n'
                                   '    point = (position[0], position[1], 0.2)\n    move_tcp(point)\n',
                  execution={'error': 'unsupported expression'}, outcome=None)
    report = summary(record)
    assert 'get_object_position' in report and 'move_tcp(point)' in report
    assert 'point' in report and 'Indexing appears at source line 3' in report
    assert 'No API dispatch recorded' in report
    assert 'There is no executed policy motion to watch' in report
    assert 'Independent task success: unknown' in report
    assert 'not the model’s private reasoning' in report
    assert 'Evidence:' not in report and '](' not in report
