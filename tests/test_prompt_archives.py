"""Archived prompts retain their historical source-hash identity."""
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

import pytest

from experiments import recover_candidate_baseline as recovery
from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments.baseline_contracts import VERSION, evaluation_inputs
from experiments.run_candidate_baseline import prepare_task


@pytest.mark.parametrize('source_name', [
    'prompts/candidate_baseline_v1.txt',
    'prompts/archived/candidate_baseline_v1.txt',
])
def test_recovery_reads_archived_prompt_without_relabeling_evidence(tmp_path, monkeypatch, source_name):
    raw = b'Historical prompt bytes\n'
    archived = tmp_path/'prompts/archived/candidate_baseline_v1.txt'
    archived.parent.mkdir(parents=True)
    archived.write_bytes(raw)
    original_hashes = {source_name: hashlib.sha256(raw).hexdigest()}
    monkeypatch.setattr(recovery, 'ROOT', tmp_path)

    actual = recovery.recovery_source_path(source_name).read_bytes()

    assert hashlib.sha256(actual).hexdigest() == original_hashes[source_name]
    assert list(original_hashes) == [source_name]
    assert not (tmp_path/'prompts/candidate_baseline_v1.txt').exists()


@pytest.mark.parametrize(('api_version', 'evaluation_version', 'relative_prompt'), [
    (2, None, 'archived/candidate_baseline_v1.txt'),
    (2, VERSION, 'archived/candidate_baseline_v4.txt'),
    (3, VERSION, 'archived/candidate_baseline_v6.txt'),
    (4, VERSION, 'archived/candidate_baseline_v7.txt'),
    (5, VERSION, 'archived/candidate_baseline_v8.txt'),
    (6, VERSION, 'archived/candidate_baseline_v9.txt'),
    (7, VERSION, 'archived/candidate_baseline_v11.txt'),
    (8, VERSION, 'candidate_baseline_v13.txt'),
])
def test_current_and_historical_apis_select_exact_default_prompt(
        api_version, evaluation_version, relative_prompt):
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O01')

    _, messages, _ = prepare_task(data, task, api_version=api_version,
                                  evaluation_version=evaluation_version)

    assert messages[0] == dict(role='system', content=(Path('prompts')/relative_prompt).read_text())


def test_v8_can_select_historical_prompt_without_name_matching_revision():
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O07')
    archived = Path('prompts/archived/candidate_baseline_v12.txt')

    _, messages, _ = prepare_task(data, task, api_version=8,
                                  evaluation_version=VERSION, prompt_path=archived)

    assert messages[0] == dict(role='system', content=archived.read_text())
    assert 'Match the core object type' not in messages[0]['content']


def test_historical_manual_check_binds_archived_prompt_hash_and_snapshot(tmp_path, monkeypatch):
    from experiments import run_manual_check as manual
    prompt_name = 'prompts/archived/candidate_baseline_v7.txt'
    raw = (manual.ROOT/prompt_name).read_bytes()
    run = subprocess.run

    def source_not_in_revision(args, **kwargs):
        # Exercise the changed-source snapshot path even after archive files are committed.
        if args[:2] == ['git', 'show']:
            return subprocess.CompletedProcess(args, 1, stdout=b'', stderr=b'')
        return run(args, **kwargs)

    monkeypatch.setattr(manual.subprocess, 'run', source_not_in_revision)
    provider = FakeProvider('No fenced policy.')
    output = tmp_path/'historical-manual'

    record = manual.run_manual(output, 'O01', provider, ModelSettings(), api_version=4)

    assert provider.calls == 1
    assert record['status'] == 'response_rejected'
    assert record['execution_invocations'] == 0
    inputs = json.loads((output/'inputs.json').read_text())
    assert inputs['source_hashes'][prompt_name] == hashlib.sha256(raw).hexdigest()
    assert 'prompts/candidate_baseline_v7.txt' not in inputs['source_hashes']
    messages = json.loads((output/'messages.json').read_text())
    assert messages[0] == dict(role='system', content=raw.decode())
    with zipfile.ZipFile(output/'source.zip') as archive:
        assert archive.read(prompt_name) == raw
