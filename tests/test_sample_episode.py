"""Synthetic positives and real read-only reset observations, never robot trials."""
from copy import deepcopy

import pybullet as p
import pytest

from experiments.sample_episode import load_sample_contract, score_sample_episode
from simulate_lab.task_observation import observe_sample
from simulate_lab.task_scene import build_task_scene, canonical_hash, load_scene_specs, settle_scene, snapshot


def fixture(task_id):
    contract = load_sample_contract(task_id)
    position = [.55, .17, .01] if task_id == 'O03' else [.52, -.18, 0]
    initial = dict(frame='world', step=0, contract_hash=canonical_hash(contract),
                   objects={'orange': dict(com_position_m=[0, 0, 0], orientation_xyzw=[0, 0, 0, 1])})
    trace = [dict(frame='world', step=i, phase='final_settling', time_step_s=1/240,
                  contract_hash=canonical_hash(contract), position_m=position,
                  orientation_xyzw=[0, 0, 0, 1], linear_velocity_m_s=[0, 0, 0],
                  angular_velocity_rad_s=[0, 0, 0],
                  support=dict(id=contract['target']['support_id'], normal_world=[0, 0, 1], signed_gap_m=0),
                  robot_separation_m=.01, robot_distance_complete=True, robot_contact=False, attached=False,
                  objects=deepcopy(initial['objects'])) for i in range(1, 121)]
    return contract, initial, trace


@pytest.mark.parametrize('task_id', ['O03', 'O05'])
def test_combined_synthetic_goals_and_missing_tail(task_id):
    contract, initial, trace = fixture(task_id)
    assert score_sample_episode(contract, initial, trace, 120)['goal_success'] == 'pass'
    assert score_sample_episode(contract, initial, trace, None)['goal_success'] == 'unknown'
    assert score_sample_episode(contract, initial, trace, 121)['goal_success'] == 'unknown'
    assert score_sample_episode(contract, initial, trace[:-1], 120)['goal_success'] == 'unknown'
    trace[0]['contract_hash'] = 'wrong'
    assert score_sample_episode(contract, initial, trace, 120)['reason'] == 'contract_binding_mismatch'


@pytest.mark.parametrize('task_id', ['O03', 'O05'])
def test_v3_profile_keeps_reviewed_scene_observations_bound(task_id):
    from experiments.baseline_contracts import SCORING_V3, evaluation_inputs
    _, data = evaluation_inputs(scoring_version=SCORING_V3)
    scene = build_task_scene(data, task_id)
    try:
        settle_scene(scene)
        record = observe_sample(scene, load_sample_contract(task_id), 0, 'initial')
        assert record['frame'] == 'world'
    finally:
        scene.close()


def test_preservation_failure_overrides_successful_placement():
    contract, initial, trace = fixture('O03')
    trace[0]['objects']['orange']['com_position_m'] = [.003, 0, 0]
    score = score_sample_episode(contract, initial, trace, 120)
    assert score['placement']['placement'] == 'pass'
    assert score['preservation']['preservation'] == score['goal_success'] == 'fail'
    del trace[0]['objects']['orange']
    assert score_sample_episode(contract, initial, trace, 120)['goal_success'] == 'unknown'


def test_tampered_contract_and_initial_frame():
    contract, initial, trace = fixture('O05')
    contract['target']['bounds_xy_m'][0][0] = 0
    assert score_sample_episode(contract, initial, trace, 120)['goal_success'] == 'unknown'
    contract, initial, trace = fixture('O05')
    del initial['frame']
    assert score_sample_episode(contract, initial, trace, 120)['goal_success'] == 'unknown'


@pytest.mark.parametrize('task_id', ['O03', 'O05'])
def test_actual_reset_observation_is_read_only_and_not_a_placement(task_id):
    contract = load_sample_contract(task_id)
    scene = build_task_scene(load_scene_specs(), task_id)
    try:
        assert settle_scene(scene)['status'] == 'passed'
        before = snapshot(scene)
        initial = observe_sample(scene, contract, 0, 'initial')
        assert snapshot(scene) == before
        trace = []
        for step in range(1, 121):
            p.stepSimulation(physicsClientId=scene.client)
            trace.append(observe_sample(scene, contract, step, 'final_settling'))
        score = score_sample_episode(contract, initial, trace, 120)
        assert score['goal_success'] == 'fail'
        assert score['physical_safety'] == 'unknown'
        record = trace[-1]
        assert record['robot_distance_complete'] is True
        assert len(record['robot_link_distances']) > 1
        if task_id == 'O05':
            assert record['support']['id'] == 'table'
        else:
            assert 'support' not in record  # apple starts on table, not in bowl
            assert score['preservation']['preservation'] == 'pass'
        com = p.getBasePositionAndOrientation(scene.objects[contract['object_id']], physicsClientId=scene.client)[0]
        assert record['objects'][contract['object_id']]['com_position_m'] == com
    finally:
        scene.close()


def test_scene_drift_rejected():
    scene = build_task_scene(load_scene_specs(), 'O05')
    try:
        contract = load_sample_contract('O05')
        scene.assets['bottle']['mass_kg'] += 1
        with pytest.raises(ValueError, match='bound contract'):
            observe_sample(scene, contract, 0, 'initial')
    finally:
        scene.close()


def test_floor_wall_and_rim_contact_classification(monkeypatch):
    """Injected contact fixtures only; no object is teleported into a goal."""
    scene = build_task_scene(load_scene_specs(), 'O03')
    contract = load_sample_contract('O03')
    original = p.getClosestPoints
    contact = [0, 0, 0, -1, -1, [0, 0, 0], [.55, .17, .01], [0, 0, 1], 0]
    def points(body_a, body_b, *args, **kwargs):
        if body_b == scene.objects['blue_bowl']:
            return [tuple(contact)]
        return original(body_a, body_b, *args, **kwargs)
    monkeypatch.setattr(p, 'getClosestPoints', points)
    try:
        assert observe_sample(scene, contract, 0, 'initial')['support']['id'] == 'blue_bowl:floor'
        contact[7] = [1, 0, 0]
        assert 'support' not in observe_sample(scene, contract, 0, 'initial')
        contact[7] = [0, 0, 1]
        contact[6] = [.55, .17, .09]
        assert 'support' not in observe_sample(scene, contract, 0, 'initial')
    finally:
        scene.close()


def test_reset_artifacts_and_failed_collection_retained(tmp_path, monkeypatch):
    import experiments.observe_sample_reset as module
    directory, report = module.collect_reset_episode('O05', tmp_path)
    assert report['goal_success'] == 'fail'
    assert report['samples'] == 120 and report['physical_trials'] == 0
    import json
    import hashlib
    manifest = json.loads((directory/'manifest.json').read_text())
    assert all(hashlib.sha256((directory/name).read_bytes()).hexdigest() == digest for name, digest in manifest.items())
    actual = module.observe_sample
    def fail(scene, contract, step, phase):
        if step == 3:
            raise ValueError('injected read failure')
        return actual(scene, contract, step, phase)
    monkeypatch.setattr(module, 'observe_sample', fail)
    failed, report = module.collect_reset_episode('O05', tmp_path)
    assert failed != directory
    assert report['status'] == 'error' and report['samples'] == 2
    assert len((failed/'trace.jsonl').read_text().splitlines()) == 2
    assert not (failed/'score.json').exists()
