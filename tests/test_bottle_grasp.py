"""Actual O05 geometry and a complete trusted reference; no live model calls."""
from copy import deepcopy

import pytest

from experiments.check_bottle_grasp import GRASP_Z_M, inspect_bottle_pose, run_reference
from simulate_lab.task_scene import load_scene_specs


@pytest.mark.parametrize('z', [.045, .055])
def test_original_grasp_and_place_heights_intersect_palm(z):
    geometry = inspect_bottle_pose(load_scene_specs(), z)
    assert geometry['palm_bottle_distance_m'] < 0
    assert geometry['palm_vertical_clearance_m'] < 0


def test_reference_clears_cap_while_fingers_overlap_bottle_body():
    geometry = inspect_bottle_pose(load_scene_specs(), GRASP_Z_M)
    assert geometry['palm_vertical_clearance_m'] >= .002
    assert geometry['palm_bottle_distance_m'] > .002
    assert all(overlap > .01 for overlap in geometry['body_finger_vertical_overlap_m'])


def test_reference_grasps_transports_and_releases_upright_with_existing_controls():
    data = load_scene_specs()
    before = deepcopy(data)
    phases = set()

    class Sink:
        def send(self, event):
            phases.add(event['physics_observation']['phase'])

    result = run_reference(data, Sink())
    assert result['status'] == 'completed', result['error']
    assert result['outcome']['task_score']['goal_success'] == 'pass'
    assert result['outcome']['task_score']['terminal_step_confirmed']
    assert result['outcome']['legacy_contact_flag_steps'] == 0
    assert result['palm_bottle_pairs_within_2mm'] == []
    grasp = next(e for e in result['events'] if e['method'] == 'close_gripper')
    assert len(grasp['details']['contact_fingers']) == 2
    assert {'grasp', 'lift', 'transfer', 'release', 'final_settling'} <= phases
    assert len(result['events']) == 8
    assert result['steps'] <= 12000
    assert data == before
