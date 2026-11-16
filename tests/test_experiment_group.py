"""Current official30 membership and recording identifiers; no legacy runner."""
from copy import deepcopy
import json
from pathlib import Path
import re

import pytest

from experiments.experiment_group import find_group_task, load_experiment_group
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
