"""Geometry regression only; sampled clearance is not continuous path safety."""

from experiments.probe_physical_scene import probe_scene


def test_candidate_scene_has_clear_endpoints_and_a_real_cavity():
    report = probe_scene()
    exclusions = {frozenset(pair) for pair in report['proposed_structural_exclusions']}
    assert report['ball_inside_cavity_distance_m'] > 0
    grasp = next(r for r in report['records'] if r['label'] == 'grasp')
    assert grasp['finger_gap_m'] > 0.04
    assert min(grasp['finger_ball_distances_m']) > 0
    assert grasp['table_distances_m']['panda_leftfinger'] > 0.01
    assert grasp['table_distances_m']['panda_rightfinger'] > 0.01
    for record in report['records']:
        assert all(frozenset(pair['links']) in exclusions for pair in record['self_overlaps'])
        assert record['bowl_min_distance_m'] > 0
        assert all(v > 0 for k, v in record['table_distances_m'].items() if k != 'panda_link0')
        if record['label'] != 'home':
            assert record['within_joint_limits']
            assert record['position_error_m'] < 0.002
    release = next(r for r in report['records'] if r['label'] == 'release')
    for sample in release['opening_samples']:
        assert min(sample['finger_bottom_z_m']) >= 0.10
        assert min(sample['finger_bowl_distance_m']) > 0
    for path in report['path_samples']:
        assert len(path['samples']) == 21
        for sample in path['samples']:
            assert not sample['nonstructural_self_overlaps']
            assert sample['nonbase_table_min_m'] > 0
            assert sample['bowl_min_m'] > 0
