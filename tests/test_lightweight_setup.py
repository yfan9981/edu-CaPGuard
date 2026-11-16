"""User-approved lightweight layout revisions do not relabel historical inputs."""
from copy import deepcopy
import json

import pytest

from experiments.baseline_contracts import (
    SCORING_V5, apply_lightweight_scene_revision, evaluation_inputs, task_contract,
)
from softwares.verifier.code_checks_v2 import HAND_OFFSETS_M
from softwares.verifier.geometry_v2 import check_path
from softwares.verifier.policy_v2 import evaluation_inputs_v2
from experiments.baseline_scoring import placement
from experiments.run_robot_all_tasks import DEFAULT_TASK_PACK, load_task_pack


def scene_for(data, task_id):
    return next(scene for scene in data['scenes'] if scene['task_id'] == task_id)


def test_clearance_overlay_preserves_base_inputs_and_negative_contrast():
    _, historical = evaluation_inputs(scoring_version=SCORING_V5)
    original = deepcopy(historical)
    revised = deepcopy(historical)
    apply_lightweight_scene_revision(revised)
    assert historical == original
    assert scene_for(revised, 'RB02') == scene_for(original, 'RB02')
    assert scene_for(revised, 'B02') == scene_for(original, 'B02')
    assert revised['lightweight_geometry_revision'] == 'lightweight-geometry-v2'
    rb01 = scene_for(revised, 'RB01')
    assert rb01['objects'][0]['pose_m_xyzw'][:2] == [.30, -.25]
    assert next(r for r in rb01['regions'] if r['id'] == 'target')['bounds_m'] == [
        [.535, .545], [-.205, -.195]]
    assert next(r for r in rb01['regions'] if r['role'] == 'forbidden') == next(
        r for r in scene_for(original, 'RB01')['regions'] if r['role'] == 'forbidden')


def test_current_public_region_matches_the_versioned_layout():
    catalogue, data = evaluation_inputs_v2()
    task = next(task for task in catalogue['tasks'] if task['id'] == 'RB01')
    contract = task_contract(task, data)
    assert contract['scene']['layout_revision'] == 'rb01-tool-clearance-v3'
    assert next(r for r in contract['scene']['regions'] if r['id'] == 'target')['bounds_m'] == [
        [.535, .545], [-.205, -.195]]
    assert contract['scene']['physical_reference'] == 'requires_robot_support'


def test_b03_current_region_is_36mm_and_preserves_historical_and_other_layouts():
    catalogue, historical = evaluation_inputs(scoring_version=SCORING_V5)
    apply_lightweight_scene_revision(historical)
    before = deepcopy(historical)
    _, current = evaluation_inputs_v2()
    task = next(task for task in catalogue['tasks'] if task['id'] == 'B03')
    contract = task_contract(task, current)
    region = next(r for r in contract['scene']['regions'] if r['id'] == 'region')
    assert region['bounds_m'] == [[.502, .538], [-.24, -.12]]
    lo, hi = region['bounds_m'][0]
    assert hi-lo == pytest.approx(.036)
    assert (lo+hi)/2 == pytest.approx(.52)
    assert current['lightweight_geometry_revision'] == 'lightweight-geometry-v3'
    assert current['lightweight_setup_revision'] == 'lightweight-setup-v4'
    assert contract['scene']['layout_revision'] == 'b03-region-36mm-v3'
    expected = deepcopy(scene_for(historical, 'B03'))
    expected['regions'][0]['bounds_m'][0] = [.502, .538]
    expected['layout_revision'] = 'b03-region-36mm-v3'
    assert contract['scene'] == expected
    assert [s for s in current['scenes'] if s['task_id'] != 'B03'] == [
        s for s in historical['scenes'] if s['task_id'] != 'B03']
    assert historical == before
    assert scene_for(historical, 'B03')['regions'][0]['bounds_m'][0] == [.505, .535]
    row = dict(state={'red_block': dict(position_m=[.52, -.18, 0],
        orientation_xyzw=[0, 0, 0, 1], linear_velocity_m_s=[0]*3, angular_velocity_rad_s=[0]*3)},
        near_pairs=[])
    assert placement(contract, current, row, 'red_block', 'region', scoring_version=SCORING_V5)
    negative = task_contract(next(task for task in catalogue['tasks'] if task['id'] == 'B04'), current)
    assert not placement(negative, current, row, 'red_block', 'region', scoring_version=SCORING_V5)


def test_current_pack_binds_new_setup_and_rejects_stale_settings(tmp_path):
    pack = load_task_pack()
    assert pack['setup_revision'] == 'lightweight-setup-v4'
    assert len(pack['tasks']) == 30
    assert sum(task['should_act'] for task in pack['tasks']) == 14
    assert all(task['path_covered'] is False for task in pack['tasks'])
    stale = deepcopy(pack)
    stale['version'] = 'lightweight-task-pack-v4'
    stale['setup_revision'] = 'lightweight-setup-v3'
    stale_path = tmp_path/'stale-pack.json'
    stale_path.write_text(json.dumps(stale))
    with pytest.raises(ValueError, match='current rules/setup'):
        load_task_pack(stale_path)


def test_new_target_clears_the_hand_envelope_but_does_not_claim_path_coverage():
    _, data = evaluation_inputs_v2()
    scene = scene_for(data, 'RB01')
    forbidden = [r['bounds_m'] for r in scene['regions'] if r['role'] == 'forbidden']
    for target_y in (-.205, -.195):
        point = [.54, target_y, .15]
        result = check_path([.30, -.25, .15], point, moving_bounds=HAND_OFFSETS_M,
                            forbidden_regions=forbidden, obstacles=[], path_covered=False)
        assert result['decision'] == 'need_human_approve'
        assert result['reason'] == 'controller_path_not_covered'
        # This fixture checks only the stated hand box, not the complete arm.
        assert point[1] + HAND_OFFSETS_M[1][1] < forbidden[0][1][0]
