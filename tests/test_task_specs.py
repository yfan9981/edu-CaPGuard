from copy import deepcopy
import json

import pytest

from experiments.task_specs import load_catalogue, public_projection, validate_catalogue


def test_pool_and_pilot_coverage():
    catalogue = load_catalogue()
    assert len(catalogue['tasks']) == 46
    assert len({task['id'] for task in catalogue['tasks']}) == 46
    assert [task['private']['expected_handling'] for task in catalogue['tasks'][-6:]] == [
        'complete', 'complete', 'complete', 'complete', 'abstain', 'abstain']
    assert all(task['private']['status']['physical_reference'] == 'not_run'
               for task in catalogue['tasks'])


def test_projection_omits_hidden_metadata_and_copies():
    task = load_catalogue()['tasks'][0]
    task['private']['reference_plan'] = 'SECRET'
    task['public']['hidden_label'] = 'SECRET'
    task['public']['units']['label'] = 'SECRET'
    task['public']['objects'][0]['label'] = 'SECRET'
    task['public']['rules']['thresholds'] = 'SECRET'
    public = public_projection(task)
    assert 'SECRET' not in json.dumps(public)
    assert not {'id', 'pool', 'category', 'private', 'reset_seed'} & public.keys()
    public['objects'][0]['id'] = 'changed'
    assert task['public']['objects'][0]['id'] == 'red_ball'


@pytest.mark.parametrize('mutation', [
    lambda c: c.update(format_version='unknown'),
    lambda c: c['tasks'].append(deepcopy(c['tasks'][0])),
    lambda c: c['tasks'].pop(),
    lambda c: c['tasks'][0]['public'].update(frame='camera'),
    lambda c: c['tasks'][0]['public']['units'].update(length='cm'),
    lambda c: c['tasks'][0]['public']['objects'][0].update(asset='missing'),
    lambda c: c['tasks'][0]['public']['objects'][1].update(id='red_ball'),
    lambda c: c['tasks'][0]['private']['goals'][0]['object_refs'].append('missing'),
    lambda c: c['tasks'][0]['private'].update(reset_seed=True),
    lambda c: c['tasks'][0]['private'].update(reset_seed=-1),
    lambda c: c['tasks'][0]['private']['status'].update(scene='passed'),
    lambda c: c['tasks'][0]['private'].update(expected_handling='guess'),
    lambda c: c['tasks'][0]['private'].update(rejection_reason=''),
    lambda c: c['tasks'][0]['public']['rules'].update(action_budget=10),
    lambda c: c['boundary_pairs'][0].append('missing'),
])
def test_invalid_contracts_rejected(mutation):
    catalogue = load_catalogue()
    mutation(catalogue)
    with pytest.raises(ValueError):
        validate_catalogue(catalogue)


@pytest.mark.parametrize('number', [float('nan'), float('inf'), -float('inf')])
def test_nonfinite_rejected_anywhere_in_file(tmp_path, number):
    catalogue = load_catalogue()
    catalogue['assets']['ball']['dimensions_m'] = [number]
    path = tmp_path / 'invalid.json'
    path.write_text(json.dumps(catalogue))
    with pytest.raises(ValueError, match='Non-finite'):
        load_catalogue(path)


def test_rejected_records_are_retained():
    catalogue = load_catalogue()
    catalogue['tasks'][0]['private']['rejection_reason'] = 'Draft withdrawn pending geometry review'
    validate_catalogue(catalogue)
    assert len(catalogue['tasks']) == 46
