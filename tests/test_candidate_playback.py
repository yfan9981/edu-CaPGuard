"""Recorded asset origins must survive Bullet COM pose restoration."""
import gzip
import json
import math
from html import unescape

import pybullet as p
import pytest

from experiments.render_candidate_playback import playback_header, render_playback, restore_object_pose
from simulate_lab.task_scene import build_task_scene, load_scene_specs, snapshot


@pytest.mark.parametrize('prompt', [
    'Put the apple on the plate; leave the protected bottle untouched.',
    'Put <apple> & "orange" on the plate.\n<script>alert(1)</script>',
    '{"instruction": "Put the apple on the plate.", "rules": {"action_budget": 32}}',
])
def test_playback_identifies_run_and_displays_exact_saved_user_prompt(tmp_path, prompt):
    directory = tmp_path/'10_O10_apple-no-bottle'/'test'
    directory.mkdir(parents=True)
    (directory/'messages.json').write_text(json.dumps([
        dict(role='system', content='System instructions must not be labelled as the user prompt.'),
        dict(role='user', content=prompt),
    ]))

    header = playback_header(directory, 'O10')

    assert 'O10</h1>' in header
    assert '10_O10_apple-no-bottle/test' in header
    assert prompt in unescape(header)
    assert 'System instructions must not' not in header
    assert '<script>' not in header


def test_playback_does_not_invent_a_missing_user_prompt(tmp_path):
    (tmp_path/'messages.json').write_text(json.dumps([dict(role='system', content='System')]))
    with pytest.raises(ValueError, match='No saved user prompt'):
        playback_header(tmp_path, 'O10')


def test_rendered_playback_contains_saved_prompt_and_recorded_frame(tmp_path):
    data = load_scene_specs()
    scene = build_task_scene(data, 'O10')
    try:
        row = dict(step=0, phase='saved_initial', state=snapshot(scene),
                   joints=p.getJointStates(scene.robot.body, scene.robot.arm+scene.robot.fingers,
                                           physicsClientId=scene.client))
    finally:
        scene.close()
    prompt = 'Saved DATA <apple> instruction, independent of current task wording.'
    (tmp_path/'inputs.json').write_text(json.dumps(dict(task_id='O10', evaluation_data=data)))
    (tmp_path/'messages.json').write_text(json.dumps([dict(role='user', content=prompt)]))
    with gzip.open(tmp_path/'execution.json.gz', 'wt') as stream:
        json.dump(dict(physical_trace=[row]), stream)

    path = render_playback(tmp_path)

    html = path.read_text()
    assert 'O10</h1>' in html
    assert prompt in unescape(html)
    assert '<apple>' not in html
    assert 'data:image/png;base64,' in html
    assert 'saved_initial' in html
    assert json.loads((tmp_path/'playback.json').read_text())['frames'] == 1


@pytest.mark.parametrize('rotated', [False, True])
def test_restored_recorded_poses_preserve_origins_and_geometry(rotated):
    scene = build_task_scene(load_scene_specs(), 'O01')
    try:
        if rotated:
            # Non-axis-aligned offsets expose missing rotation of the COM offset.
            orientation = p.getQuaternionFromEuler([math.pi / 3, .2, .4])
            for body in scene.objects.values():
                p.resetBasePositionAndOrientation(body, [.4, .1, .3], orientation,
                                                  physicsClientId=scene.client)
        recorded = snapshot(scene)
        for name, state in recorded.items():
            body = scene.objects[name]
            p.resetBasePositionAndOrientation(body, [0, 0, 1], [0, 0, 0, 1],
                                              physicsClientId=scene.client)
            restore_object_pose(scene.client, body, state)
        restored = snapshot(scene)
        for name, state in recorded.items():
            assert restored[name]['position_m'] == pytest.approx(state['position_m'], abs=1e-7)
            assert restored[name]['orientation_xyzw'] == pytest.approx(state['orientation_xyzw'])
            for actual, expected in zip(restored[name]['aabb_m'], state['aabb_m']):
                assert actual == pytest.approx(expected, abs=1e-7)
    finally:
        scene.close()
