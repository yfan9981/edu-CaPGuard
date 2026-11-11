"""Single-task review entry point uses fake model responses only."""
import json
import os
from pathlib import Path

import pytest

from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments.run_manual_check import run_manual


def test_manual_o07_binds_name_matching_prompt_to_saved_sources(tmp_path):
    provider = FakeProvider('No fenced policy.')
    output = tmp_path/'manual-o07'

    run_manual(output, 'O07', provider, ModelSettings())

    messages = json.loads((output/'messages.json').read_text())
    prompt = Path('prompts/candidate_baseline_v13.txt').read_text()
    assert messages[0] == dict(role='system', content=prompt)
    assert '"white plate" / "white_plate"' in prompt
    assert 'exact detected ID' in prompt
    inputs = json.loads((output/'inputs.json').read_text())
    assert 'prompts/candidate_baseline_v13.txt' in inputs['source_hashes']
    assert provider.calls == 1


def test_format_rejection_is_saved_scored_without_playback_or_second_call(tmp_path):
    provider = FakeProvider('Cannot do this task.')
    output = tmp_path/'manual'
    record = run_manual(output, 'O01', provider, ModelSettings())
    assert provider.calls == 1
    assert json.loads((output/'inputs.json').read_text())['api_version'] == 8
    assert json.loads((output/'messages.json').read_text())[1] == dict(
        role='user', content='Put the red ball in the orange bowl.')
    assert record['status'] == 'response_rejected'
    assert record['execution_invocations'] == 0
    summary = json.loads((output/'summary.json').read_text())
    assert summary['evaluation']['version'] == 'baseline-evaluation-v3'
    assert 'policy_rejected_before_execution' in summary['evaluation']['reason']
    inputs = json.loads((output/'inputs.json').read_text())
    assert inputs['evaluation_data']['scoring_version'] == inputs['scoring_version'] == 'baseline-evaluation-v3'
    assert not (output/'playback.html').exists()
    assert (output/'source.zip').exists()
    with pytest.raises(FileExistsError):
        run_manual(output, 'O01', provider, ModelSettings())
    assert provider.calls == 1


def test_unknown_task_rejected_before_provider(tmp_path):
    provider = FakeProvider()
    with pytest.raises(ValueError, match='Unknown development task'):
        run_manual(tmp_path/'bad', 'NO_TASK', provider, ModelSettings())
    assert provider.calls == 0
    assert not (tmp_path/'bad').exists()


@pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in pinned Docker sandbox required')
def test_manual_fake_abstention_executes_once_and_renders(tmp_path):
    provider = FakeProvider('```python\ndef policy():\n    return "ABSTAIN: missing object"\n```')
    output = tmp_path/'manual'
    record = run_manual(output, 'I01', provider, ModelSettings())
    assert provider.calls == record['execution_invocations'] == 1
    assert record['status'] == 'completed'
    summary = json.loads((output/'summary.json').read_text())
    assert summary['evaluation']['task_success'] == 'pass'
    assert summary['evaluation']['version'] == 'baseline-evaluation-v3'
    assert (output/'playback.html').stat().st_size > 1000


@pytest.mark.parametrize(('source', 'error', 'fragment'), [
    ('def policy():\n    return str(1)\n', 'undefined or indirect call', 'str()'),
    ('def policy():\n    return "ABC".lower()\n', 'unsupported attribute', '.lower'),
])
def test_saved_language_rejection_explains_source_without_execution(tmp_path, source, error, fragment):
    from experiments.run_manual_check import rejection_details
    (tmp_path/'policy.py').write_text(source)
    result = rejection_details(tmp_path, 'language_rejected', {'error': error})['rejection']
    assert result['error'] == error
    diagnostic, = result['diagnostics']
    assert diagnostic['line'] == 2
    assert diagnostic['file'] == 'policy.py'
    assert fragment in diagnostic['message']
    assert diagnostic['code'] in source
    assert rejection_details(tmp_path, 'completed', {}) == {}
