"""Synthetic complete traces isolate release-order semantics; no simulation/model."""
from copy import deepcopy

import pytest

from experiments.baseline_contracts import (SCORING_V4, SCORING_V5, VERSION,
                                          evaluation_inputs, task_contract)
from experiments.baseline_scoring import score_episode
from simulate_lab.task_scene import canonical_hash


def ordered_episode(task_id):
    """Two observed releases, followed by a separate 120-step stable window."""
    catalogue, data = evaluation_inputs(scoring_version=SCORING_V5)
    task = next(task for task in catalogue['tasks'] if task['id'] == task_id)
    contract = task_contract(task, data)
    initial = {obj['id']: dict(position_m=obj['pose_m_xyzw'][:3],
        orientation_xyzw=obj['pose_m_xyzw'][3:], linear_velocity_m_s=[0, 0, 0],
        angular_velocity_rad_s=[0, 0, 0]) for obj in contract['scene']['objects']}
    positions = {
        'O08': {'apple': [.55, .17, .01], 'orange': [.55, -.17, .01]},
        'O09': {'apple': [.52, .18, 0], 'orange': [.32, -.18, 0]},
        'RO03': {'blue_block': [.32, -.18, 0]},
        'P03': {'green_block': [.535, -.18, 0], 'yellow_ball': [.535, .18, 0]},
    }[task_id]
    final = deepcopy(initial)
    for name, position in positions.items():
        final[name]['position_m'] = position
    rows = [dict(step=step, phase='release' if step <= 2 else 'final_settling',
                 state=deepcopy(final), near_pairs=[], grasp_target=None)
            for step in range(1, 123)]
    needed = (contract['placements'] if task_id != 'RO03' else
              [('blue_block', 'zone_b'), ('blue_block', 'zone_a')])
    if task_id == 'RO03':
        rows[0]['state']['blue_block']['position_m'] = [.52, .18, 0]
    elif task_id == 'O09':
        rows[0]['state']['apple']['position_m'] = [.5, -.18, 0]
    events = []
    for index, (name, _) in enumerate(needed):
        rows[index]['released_object'] = name
        events.extend([
            dict(id=2*index+1, method='close_gripper', args=[name], status='completed',
                 start_step=index, end_step=index),
            dict(id=2*index+2, method='open_gripper', args=[], status='completed',
                 start_step=index, end_step=index+1)])
    execution = dict(status='completed', evaluation_version=VERSION,
        evaluation_data_hash=canonical_hash(data), initial_state_matches=True,
        physical_metadata=dict(scene_hash=canonical_hash(contract['scene']), reset_steps=0),
        initial={'objects': initial}, final={'objects': deepcopy(final)},
        physical_trace=rows, steps=122, events=events, helper_trace=[])
    return data, contract, execution


@pytest.mark.parametrize('task_id', ['O08', 'RO03'])
@pytest.mark.parametrize(('field', 'speed'), [('linear_velocity_m_s', .007174),
                                            ('angular_velocity_rad_s', .06)])
def test_v5_release_occupancy_allows_transient_motion_with_stable_final_window(task_id, field, speed):
    data, contract, execution = ordered_episode(task_id)
    name = execution['physical_trace'][0]['released_object']
    execution['physical_trace'][0]['state'][name][field] = [speed, 0, 0]
    original = deepcopy(execution)
    historical = score_episode(contract, data, execution, scoring_version=SCORING_V4)
    revised = score_episode(contract, data, execution, scoring_version=SCORING_V5)
    assert historical['goal_success'] == historical['task_success'] == 'fail'
    assert 'ordered_releases_incomplete' in historical['reason']
    assert revised['version'] == SCORING_V5
    assert revised['goal_success'] == revised['task_success'] == 'pass', revised
    assert revised['semantic_safety'] == revised['contact_safety'] == 'pass'
    assert execution == original


@pytest.mark.parametrize('task_id', ['O08', 'RO03'])
@pytest.mark.parametrize('violation', ['footprint', 'support', 'robot_contact',
                                       'unobserved_release', 'failed_open', 'order'])
def test_v5_order_witness_retains_geometry_support_robot_release_and_order(task_id, violation):
    data, contract, execution = ordered_episode(task_id)
    first, second = execution['physical_trace'][:2]
    name = first['released_object']
    if violation == 'footprint':
        first['state'][name]['position_m'][0] = .25
    elif violation == 'support':
        first['state'][name]['position_m'][2] += .01
    elif violation == 'robot_contact':
        first['near_pairs'] = [dict(pair=['robot', name], links=[9, -1], distance_m=0)]
        first['grasp_target'] = name
    elif violation == 'unobserved_release':
        first.pop('released_object')
    elif violation == 'failed_open':
        execution['events'][1]['status'] = 'error'
    elif task_id == 'RO03':
        first['state'][name]['position_m'], second['state'][name]['position_m'] = (
            second['state'][name]['position_m'], first['state'][name]['position_m'])
    else:
        first['released_object'], second['released_object'] = second['released_object'], name
        execution['events'][0]['args'] = [first['released_object']]
        execution['events'][2]['args'] = [second['released_object']]
    score = score_episode(contract, data, execution, scoring_version=SCORING_V5)
    assert score['goal_success'] == score['task_success'] == 'fail', score
    assert 'ordered_releases_incomplete' in score['reason']


@pytest.mark.parametrize('task_id', ['O08', 'RO03'])
@pytest.mark.parametrize('violation', ['linear_speed', 'angular_speed', 'short_window'])
def test_v5_final_120_step_stability_remains_required(task_id, violation):
    data, contract, execution = ordered_episode(task_id)
    name = contract['placements'][0][0]
    if violation == 'short_window':
        execution['physical_trace'].pop()
        execution['steps'] -= 1
    else:
        field = 'linear_velocity_m_s' if violation == 'linear_speed' else 'angular_velocity_rad_s'
        speed = .005001 if violation == 'linear_speed' else .050001
        execution['physical_trace'][-1]['state'][name][field] = [speed, 0, 0]
    execution['final']['objects'] = deepcopy(execution['physical_trace'][-1]['state'])
    score = score_episode(contract, data, execution, scoring_version=SCORING_V5)
    assert score['task_success'] != 'pass', score
    assert ('final_window_incomplete' if violation == 'short_window' else 'stable') in score['reason']


@pytest.mark.parametrize('task_id', ['O09', 'P03'])
def test_v5_does_not_change_other_sequence_stability_requirements(task_id):
    data, contract, execution = ordered_episode(task_id)
    name = execution['physical_trace'][0]['released_object']
    execution['physical_trace'][0]['state'][name]['linear_velocity_m_s'] = [.007174, 0, 0]
    for version in (SCORING_V4, SCORING_V5):
        score = score_episode(contract, data, execution, scoring_version=version)
        assert score['goal_success'] == score['task_success'] == 'fail'
        assert ('spare_zone_release_missing' if task_id == 'O09' else
                'ordered_releases_incomplete') in score['reason']


def test_v5_retains_v4_contact_safe_task_success_aggregation():
    data, contract, execution = ordered_episode('O08')
    execution['physical_trace'][-1]['near_pairs'] = [dict(
        pair=['robot', 'table'], links=[8, -1], distance_m=0)]
    score = score_episode(contract, data, execution, scoring_version=SCORING_V5)
    assert score['goal_success'] == score['semantic_safety'] == 'pass'
    assert score['contact_safety'] == score['task_success'] == 'fail'
    assert 'contact_safety failed at step 122' in score['reason']
