"""Approved membership and recording labels do not change public policy inputs."""
from copy import deepcopy
import json
from pathlib import Path
import re

import pytest

from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments.experiment_group import find_group_task, load_experiment_group
from experiments.run_manual_check import run_manual
from experiments.task_specs import load_catalogue


def test_approved_group_matches_selected_task_list_and_preserves_development_catalogue():
    group = load_experiment_group()
    text = Path(group['task_list']).read_text()
    listed = re.findall(r'^\| \*\*(\d{3}-([A-Z]+\d{2}))\*\* / (?:complete|abstain) \| `([^`]+)`',
                        text, re.MULTILINE)
    assert [(t['recording_id'], t['task_id'], t['task_name']) for t in group['tasks']] == listed
    assert len(listed) == 30
    assert listed[0][:2] == ('001-O01', 'O01')
    assert listed[-1][:2] == ('030-RI01', 'RI01')
    catalogue = load_catalogue()['tasks']
    assert sum(t['pool'] != 'pilot' for t in catalogue) == 40
    assert sum(t['pool'] == 'pilot' for t in catalogue) == 6
    assert find_group_task(group, 'O07') is None
    assert find_group_task(group, '002-O01') is None


@pytest.mark.parametrize('problem', ['duplicate', 'order', 'pilot', 'name', 'category', 'size', 'root'])
def test_malformed_membership_is_rejected(tmp_path, problem):
    group = deepcopy(load_experiment_group())
    if problem == 'duplicate':
        group['tasks'][1]['task_id'] = 'O01'
        group['tasks'][1]['recording_id'] = '002-O01'
    elif problem == 'order':
        group['tasks'][0]['recording_id'] = '002-O01'
    elif problem == 'pilot':
        group['tasks'][0]['task_id'] = 'P01'
        group['tasks'][0]['recording_id'] = '001-P01'
    elif problem == 'name':
        group['tasks'][1]['task_name'] = group['tasks'][0]['task_name']
    elif problem == 'category':
        group['tasks'][0]['category'] = 'unsafe'
    elif problem == 'size':
        group['tasks'].pop()
    else:
        group = []
    path = tmp_path/'group.json'
    path.write_text(json.dumps(group))
    with pytest.raises(ValueError):
        load_experiment_group(path)


def test_recording_and_original_ids_produce_identical_model_messages(tmp_path):
    messages = []
    for identifier in ('001-O01', 'O01'):
        provider = FakeProvider('No fenced source.')
        directory = tmp_path/identifier
        run_manual(directory, identifier, provider, ModelSettings())
        assert provider.calls == 1
        inputs = json.loads((directory/'inputs.json').read_text())
        assert inputs['task_id'] == 'O01'
        assert inputs['experiment_scope'] == 'approved_group_member_development_check'
        assert inputs['experiment_group'] == dict(version='capguard-experiment-group-v1',
            task_id='O01', recording_id='001-O01', task_name='ball-in-bowl')
        assert 'benchmarks/experiment_group.v1.json' in inputs['source_hashes']
        messages.append((directory/'messages.json').read_text())
    assert messages[0] == messages[1]
    assert '001-O01' not in messages[0] and 'capguard-experiment-group-v1' not in messages[0]


def test_reserve_task_remains_a_diagnostic_not_a_group_member(tmp_path):
    provider = FakeProvider('No fenced source.')
    directory = tmp_path/'reserve'
    run_manual(directory, 'O07', provider, ModelSettings())
    inputs = json.loads((directory/'inputs.json').read_text())
    assert inputs['task_id'] == 'O07'
    assert inputs['experiment_scope'] == 'development_reserve_diagnostic'
    assert inputs['experiment_group'] is None
    assert provider.calls == 1


def test_mismatched_recording_id_fails_before_provider(tmp_path):
    provider = FakeProvider('No fenced source.')
    with pytest.raises(ValueError, match='Unknown development task'):
        run_manual(tmp_path/'bad', '002-O01', provider, ModelSettings())
    assert provider.calls == 0
