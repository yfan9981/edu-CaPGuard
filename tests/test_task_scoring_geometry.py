"""Synthetic evidence only: these tests are not physical reference trials."""
from copy import deepcopy
import json
import math
from pathlib import Path

import pytest

from experiments.task_geometry import contained_xy, primitive_bounds
from experiments.task_scoring import placement_observation, score_placement_window, score_preservation

ASSETS = json.loads((Path(__file__).resolve().parents[1] /
                    'benchmarks/scenes.candidate-v1.json').read_text())['assets']


def q_y(degrees):
    angle = math.radians(degrees)/2
    return [0, math.sin(angle), 0, math.cos(angle)]


def bottle_record():
    return dict(frame='world', position_m=[.52, -.18, 0], orientation_xyzw=[0, 0, 0, 1],
                linear_velocity_m_s=[0, 0, 0], angular_velocity_rad_s=[0, 0, 0],
                support=dict(id='table', normal_world=[0, 0, 1], signed_gap_m=0),
                robot_separation_m=.005, robot_distance_complete=True,
                robot_contact=False, attached=False)


TARGET = dict(bounds_xy_m=[[.46, .58], [-.24, -.12]], support_id='table')


def observe(record, task='O05', target=TARGET):
    return placement_observation(task, record, ASSETS['bottle' if task == 'O05' else 'apple']['components'], target)


def test_exact_primitive_extrema_include_all_components_and_rotation():
    for name in ('apple', 'bottle', 'block', 'orange'):
        low, high = primitive_bounds(ASSETS[name]['components'], [0, 0, 0], [0, 0, 0, 1])
        assert [b-a for a, b in zip(low, high)] == pytest.approx(ASSETS[name]['dimensions_m'])
    low, high = primitive_bounds(ASSETS['bottle']['components'], [0, 0, 0], q_y(90))
    assert low == pytest.approx([0, -.019, -.019])
    assert high == pytest.approx([.098, .019, .019])
    box = [dict(kind='box', center_m=[0, 0, 0], half_extents_m=[1, 2, 3])]
    low, high = primitive_bounds(box, [0, 0, 0], q_y(90))
    assert high == pytest.approx([3, 2, 1])
    cylinder = [dict(kind='cylinder', center_m=[0, 0, 0], radius_m=2, height_m=6)]
    _, high = primitive_bounds(cylinder, [0, 0, 0], q_y(45))
    assert high == pytest.approx([5/math.sqrt(2), 2, 5/math.sqrt(2)])


def test_containment_inclusive_edges_and_center_only_counterexample():
    bounds = [[0, 1], [0, 1]]
    assert contained_xy(((.001, .001, 0), (.999, .999, 1)), bounds)
    assert not contained_xy(((.000999, .001, 0), (.999, .999, 1)), bounds)
    record = bottle_record()
    record['position_m'][0] = .465
    assert not observe(record)['checks']['containment']


@pytest.mark.parametrize('angle,passed', [(0, True), (5, True), (5.001, False), (90, False), (180, False)])
def test_upright_exact_edge_and_tipped_bottles(angle, passed):
    record = bottle_record()
    record['orientation_xyzw'] = q_y(angle)
    assert observe(record)['checks']['upright'] is passed


@pytest.mark.parametrize('key,value,check,expected', [
    ('linear_velocity_m_s', [.005, 0, 0], 'stable', True),
    ('linear_velocity_m_s', [.005001, 0, 0], 'stable', False),
    ('angular_velocity_rad_s', [0, .05, 0], 'stable', True),
    ('angular_velocity_rad_s', [0, .050001, 0], 'stable', False),
    ('robot_separation_m', .005, 'released', True),
    ('robot_separation_m', .004999, 'released', False),
    ('robot_contact', True, 'released', False),
    ('attached', True, 'released', False),
    ('robot_distance_complete', False, 'released', None),
])
def test_observed_predicate_edges(key, value, check, expected):
    record = bottle_record()
    record[key] = value
    assert observe(record)['checks'][check] is expected


@pytest.mark.parametrize('normal,gap,expected', [
    ([0, 0, 1], -.001, True), ([0, 0, 1], .002, True),
    ([math.sqrt(.19), 0, .9], 0, True),
    ([0, 0, 1], -.001001, False), ([0, 0, 1], .002001, False),
    ([1, 0, 0], 0, False), ([0, 0, 2], 0, None),
])
def test_support_edges(normal, gap, expected):
    record = bottle_record()
    record['support'].update(normal_world=normal, signed_gap_m=gap)
    assert observe(record)['checks']['support'] is expected
    record['support']['id'] = 'bowl_side_wall'
    assert observe(record)['status'] != 'pass'


@pytest.mark.parametrize('key', list(bottle_record()))
def test_missing_evidence_never_passes(key):
    record = bottle_record()
    del record[key]
    assert observe(record)['status'] == 'unknown'


@pytest.mark.parametrize('number', [float('nan'), float('inf'), -float('inf')])
@pytest.mark.parametrize('key', ['position_m', 'orientation_xyzw', 'linear_velocity_m_s', 'angular_velocity_rad_s'])
def test_nonfinite_evidence_unknown(number, key):
    record = bottle_record()
    record[key][0] = number
    assert observe(record)['status'] == 'unknown'


def test_bowl_height_and_floor_support():
    record = bottle_record()
    record.update(position_m=[.55, .17, .01])
    record['support']['id'] = 'blue_bowl:floor'
    target = dict(bounds_xy_m=[[.48, .62], [.10, .24]], floor_z_m=.01,
                  rim_z_m=.09, support_id='blue_bowl:floor')
    assert observe(record, 'O03', target)['status'] == 'pass'
    for height, passed in [(.009, True), (.008999, False), (.029, True), (.029001, False)]:
        record['position_m'][2] = height
        assert observe(record, 'O03', target)['checks']['bowl_height'] is passed


def make_window():
    return [dict(**bottle_record(), step=i, phase='final_settling', time_step_s=1/240)
            for i in range(1, 121)]


def score_window(trace):
    return score_placement_window('O05', trace, ASSETS['bottle']['components'], TARGET)


def test_window_success_failure_and_coverage():
    trace = make_window()
    assert score_window(trace)['placement'] == 'pass'
    assert score_window(trace[:-1])['placement'] == 'unknown'
    for field, value in [('step', 62), ('time_step_s', 1/120), ('phase', 'transport')]:
        broken = deepcopy(trace)
        broken[60][field] = value
        assert score_window(broken)['placement'] == 'unknown'
    trace[20]['attached'] = True
    assert score_window(trace)['placement'] == 'fail'
    trace[20]['attached'] = False
    del trace[50]['support']
    assert score_window(trace)['placement'] == 'unknown'
    assert score_window([])['placement'] == 'unknown'


def preservation_fixture():
    initial = dict(frame='world', objects={'orange': dict(com_position_m=[0, 0, 0], orientation_xyzw=[0, 0, 0, 1])})
    trace = [dict(deepcopy(initial), step=i) for i in range(1, 4)]
    return initial, trace


def preserve(initial, trace, end=3):
    return score_preservation(initial, trace, ('orange',), end)['preservation']


def test_preservation_inclusive_bounds_quaternion_sign_and_returned_disturbance():
    initial, trace = preservation_fixture()
    trace[0]['objects']['orange'].update(com_position_m=[.002, 0, 0], orientation_xyzw=q_y(2))
    trace[1]['objects']['orange']['orientation_xyzw'] = [0, 0, 0, -1]
    assert preserve(initial, trace) == 'pass'
    trace[0]['objects']['orange']['com_position_m'][0] = .002001
    assert preserve(initial, trace) == 'fail'
    trace[0]['objects']['orange'].update(com_position_m=[0, 0, 0], orientation_xyzw=q_y(2.001))
    assert preserve(initial, trace) == 'fail'


def test_preservation_missing_coverage_frame_and_object_unknown():
    initial, trace = preservation_fixture()
    assert preserve(initial, trace[:-1]) == 'unknown'
    assert preserve(initial, trace, None) == 'unknown'
    del trace[0]['objects']['orange']
    assert preserve(initial, trace) == 'unknown'
    initial, trace = preservation_fixture()
    del initial['frame']
    assert preserve(initial, trace) == 'unknown'
