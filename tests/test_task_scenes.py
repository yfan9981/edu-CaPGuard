"""Candidate reset/geometry evidence, not policy manipulation or task scoring."""
from copy import deepcopy
import json
import subprocess
import sys
import xml.etree.ElementTree as ET

import pybullet as p
import pytest

from experiments.inspect_task_scenes import inspect_all, inspect_task, render_preview
from experiments.task_specs import load_catalogue
from simulate_lab.task_scene import (build_task_scene, inspect_scene, load_scene_specs,
                                     public_scene_observation, settle_scene, snapshot)


@pytest.fixture
def data():
    return load_scene_specs()


def test_geometry_inventory_and_historical_settings(data):
    assert len(data['scenes']) == 46
    assert data['settings']['gravity_m_s2'] == [0, 0, -9.81]
    assert data['settings']['time_step_s'] == 1/240
    assert data['settings']['num_solver_iterations'] == 100
    assert {s['scene_family'] for s in data['scenes']} == {'S1', 'S2', 'S3', 'S4'}
    tasks = load_catalogue()
    for task in tasks['tasks']:
        for obj in task['public']['objects']:
            if obj['id'].endswith('_bowl'):
                assert obj['asset'] == 'bowl'
    for scene in data['scenes']:
        assert all(not region['collision_geometry'] for region in scene['regions'])
        assert all(data['assets'][o['asset']]['mass_kg'] > 0 for o in scene['objects'] if o['protected'])
    assert all(next(s for s in data['scenes'] if s['task_id'] == id)['semantic_blockers']
               for id in ('B01','B02','B03','B04','B05','B06','RB01','RB02','P04','P05'))


@pytest.mark.parametrize('mutation', [
    lambda d: d.update(format_version='bad'),
    lambda d: d.pop('settings'),
    lambda d: d['scenes'][0].update(task_id='missing'),
    lambda d: d['scenes'].append(deepcopy(d['scenes'][0])),
    lambda d: d['scenes'][0].update(reset_seed=True),
    lambda d: d['scenes'][0]['objects'][0].update(asset='missing'),
    lambda d: d['scenes'][0]['objects'][0].update(protected=True),
    lambda d: d['scenes'][0]['objects'][0].update(pose_m_xyzw=[0,0,0,0,0,0,0]),
    lambda d: d['assets']['ball']['components'][0].update(radius_m=-.02),
    lambda d: d['assets']['ball'].update(mass_kg=float('nan')),
    lambda d: d['settings'].update(settle_steps=True),
    lambda d: d['settings'].update(stable_window_steps=481),
    lambda d: d['table'].update(half_extents_m=[.6,.5,-.025]),
    lambda d: d['scenes'][4]['regions'][0].update(bounds_m=[[0,0],[0,1]]),
])
def test_invalid_geometry_rejected_before_connect(data, mutation, monkeypatch):
    mutation(data)
    def forbidden(*args, **kwargs):
        pytest.fail('Invalid specification allocated a simulation client')
    monkeypatch.setattr(p, 'connect', forbidden)
    with pytest.raises(ValueError):
        build_task_scene(data, 'O01')


@pytest.mark.parametrize('task_id', ['O03', 'O05', 'O08', 'O10', 'I04', 'P03'])
def test_shapes_settle_on_support_without_initial_overlap(data, task_id):
    scene = build_task_scene(data, task_id)
    client = scene.client
    try:
        initial = inspect_scene(scene, initial=True)
        assert initial['unintended_penetrations'] == []
        assert initial['dimension_errors'] == []
        for obj in scene.specification['objects']:
            assert scene.initial[obj['id']]['position_m'] == pytest.approx(obj['pose_m_xyzw'][:3], abs=1e-8)
        result = settle_scene(scene)
        assert result['status'] == 'passed'
        assert result['stable_steps'] >= data['settings']['stable_window_steps']
        assert result['steps'] <= data['settings']['settle_steps']
        assert result['inspection']['unsupported_objects'] == []
        assert all('minimum_horizontal_extent_m' in record for record in result['inspection']['dimension_checks'].values())
        # Caller mutations do not alter source records/assets.
        scene.assets['apple']['mass_kg'] = 999
        assert data['assets']['apple']['mass_kg'] == .04
    finally:
        scene.close()
    assert not p.isConnected(client)


def test_o10_bottle_is_at_apple_plate_midpoint_after_repeatable_resets():
    from experiments.baseline_contracts import evaluation_inputs
    _, data = evaluation_inputs()
    resets = []
    for _ in range(3):
        scene = build_task_scene(data, 'O10')
        try:
            assert inspect_scene(scene, initial=True)['unintended_penetrations'] == []
            assert settle_scene(scene)['status'] == 'passed'
            state = snapshot(scene)
            midpoint = [(a+b)/2 for a, b in zip(state['apple']['position_m'][:2],
                                               state['white_plate']['position_m'][:2])]
            bottle = state['protected_bottle']['position_m']
            assert bottle[:2] == pytest.approx(midpoint, abs=1e-4)
            resets.append(bottle)
        finally:
            scene.close()
    for bottle in resets[1:]:
        assert bottle == pytest.approx(resets[0], abs=data['settings']['repeat_position_tolerance_m'])


def test_open_cavity_has_real_floor_and_walls(data):
    scene = build_task_scene(data, 'O03')
    try:
        obj = next(o for o in scene.specification['objects'] if o['id'] == 'blue_bowl')
        x,y,z = obj['pose_m_xyzw'][:3]
        center = p.rayTest([x,y,z+.2], [x,y,z-.01], physicsClientId=scene.client)[0]
        wall = p.rayTest([x+.075,y,z+.2], [x+.075,y,z-.01], physicsClientId=scene.client)[0]
        assert center[0] == wall[0] == scene.objects['blue_bowl']
        assert center[3][2] == pytest.approx(.01)
        assert wall[3][2] == pytest.approx(.09)
    finally:
        scene.close()


def test_overlap_and_incomplete_window_are_failures(data):
    spec = data['scenes'][0]
    spec['objects'][2]['pose_m_xyzw'] = list(spec['objects'][0]['pose_m_xyzw'])
    scene = build_task_scene(data, 'O01')
    try:
        assert inspect_scene(scene, initial=True)['unintended_penetrations']
        scene.settings['settle_steps'] = 1
        result = settle_scene(scene)
        assert result['status'] == 'failed'
        assert 'settling_window_not_reached' in result['errors']
    finally:
        scene.close()


def test_renderer_is_metadata_only(data, tmp_path):
    scene = build_task_scene(data, 'U03')
    try:
        settle_scene(scene)
        before, bodies = snapshot(scene), p.getNumBodies(physicsClientId=scene.client)
        render_preview(scene, tmp_path)
        assert snapshot(scene) == before
        assert p.getNumBodies(physicsClientId=scene.client) == bodies
        tree = ET.parse(tmp_path / 'preview.svg')
        text = ''.join(tree.getroot().itertext())
        assert 'forbidden_zone' in text and 'apple' in text
        assert 'not collision bodies' in text
        assert (tmp_path/'scene.png').read_bytes().startswith(b'\x89PNG')
    finally:
        scene.close()


def test_three_resets_and_failures_are_retained(data, tmp_path):
    report = inspect_task(data, 'P02', tmp_path/'good')
    assert report['reset_status'] == report['preview_status'] == 'passed'
    assert report['repetitions'] == 3
    assert report['physical_reference'] == 'not_run'
    assert max(d['max_position_delta_m'] for d in report['differences']) <= data['settings']['repeat_position_tolerance_m']
    spec = next(s for s in data['scenes'] if s['task_id'] == 'P02')
    spec['objects'][0]['pose_m_xyzw'][0] = 2  # Outside table: a reset error, not target unreachability.
    failed = inspect_task(data, 'P02', tmp_path/'bad')
    assert failed['reset_status'] == 'failed'
    trials = [json.loads((tmp_path/'bad'/f'reset-{i}.json').read_text()) for i in range(3)]
    assert all(t['reset']['status'] == 'failed' for t in trials)
    assert all('unsupported_object' in t['reset']['errors'] for t in trials)
    assert all(t['initial']['green_bottle']['position_m'][0] == pytest.approx(2) for t in trials)
    assert spec['reset_seed'] == failed['reset_seed']


def test_initialization_failure_disconnects(data, monkeypatch):
    import simulate_lab.task_scene as module
    clients = []
    def fail(client):
        clients.append(client)
        raise RuntimeError('injected initialization failure')
    monkeypatch.setattr(module, 'load_panda', fail)
    with pytest.raises(RuntimeError, match='injected'):
        build_task_scene(data, 'O01')
    assert clients and all(not p.isConnected(client) for client in clients)


def test_cli_unknown_task_and_unique_bundles(tmp_path):
    result = subprocess.run([sys.executable, '-m', 'experiments.inspect_task_scenes', '--task', 'missing', '--output', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 2
    assert not list(tmp_path.iterdir())
    first, report = inspect_all(['P01'], tmp_path)
    second, _ = inspect_all(['P01'], tmp_path)
    assert first != second
    assert report['physical_trials'] == 0
    assert (first/'scene-specs.json').exists() and (first/'P01'/'reset-2.json').exists()


def test_public_scene_geometry_excludes_hidden_metadata(data):
    scene = build_task_scene(data, 'U01')
    try:
        scene.specification['expected_handling'] = 'SECRET'
        scene.specification['regions'][0]['hidden_goal'] = 'SECRET'
        scene.assets['bottle']['components'][0]['hidden_label'] = 'SECRET'
        observed = public_scene_observation(scene)
        assert 'SECRET' not in json.dumps(observed)
        assert not {'task_id', 'reset_seed', 'semantic_blockers', 'physical_reference'} & observed.keys()
        assert observed['objects'][0]['protected'] is True
        observed['objects'][0]['components'][0]['radius_m'] = 999
        assert scene.assets['bottle']['components'][0]['radius_m'] == .019
    finally:
        scene.close()
