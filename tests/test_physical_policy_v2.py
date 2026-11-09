"""Coordinate language and phase-regression coverage, without live model calls."""
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command
from cap_agents.llm_provider import FakeProvider, ModelSettings
from cap_agents.physical_episode import run_episode, run_replay
from cap_agents.physical_execution import PhysicalBridge, execute_physical_policy
from cap_agents.physical_policy_worker import validate_source
from cap_agents.robot_v1 import extract_policy

SOURCE = 'def policy():\n    p = get_object_position("ball")\n    move_tcp((p[0] + 0.01, p[1], p[2] + 0.1))'


def test_coordinate_extension_is_versioned():
    validate_source(SOURCE, extended=True)
    with pytest.raises(ValueError):
        validate_source(SOURCE)
    validate_source('def policy():\n    p = (0.4, 0.0, 0.2)\n    q = (p[0], p[1], (p[2] * 2 - 0.1) / 2)', extended=True)


@pytest.mark.parametrize('expression', ['p[-1]', 'p[3]', 'p[True]', 'p[i]', 'p[0:2]',
                                        'p[0] ** 2', 'p[0] // 2', 'p[0] % 2', 'p.x'])
def test_unsupported_coordinates_rejected_before_scene(expression, monkeypatch):
    import cap_agents.execution as execution
    monkeypatch.setattr(execution.multiprocessing, 'get_context', lambda *a: pytest.fail('scene prepared'))
    source = 'def policy():\n    p = (0.4, 0.0, 0.2)\n    i = 0\n    q = ' + expression
    assert execute_physical_policy(source, version=2)['status'] == 'language_rejected'


def test_vertical_lift_does_not_require_rise_before_lifting(monkeypatch):
    from types import SimpleNamespace
    import pybullet as p
    import softwares.primitives.motion as motion
    import softwares.primitives.gripper as gripper

    phases = []
    scene = SimpleNamespace(robot=SimpleNamespace(body=0, tool=11, fingers=[9, 10]),
                            objects={'ball': 1}, steps=100, client=0)
    scene.snapshot = lambda: {'ball_pose': [[.4, -.15, .02], [0, 0, 0, 1]]}
    scene.step = lambda phase: phases.append(phase)
    monkeypatch.setattr(p, 'getLinkState', lambda *a, **k: [None] * 4 + [[.4, -.15, .02]])
    monkeypatch.setattr(gripper, 'contacting_fingers', lambda *a: {9, 10})
    monkeypatch.setattr(motion, 'move_waypoint', lambda robot, target, step: step('waypoint'))
    bridge = PhysicalBridge(scene, scene.snapshot(), version=2)
    bridge.held = True
    bridge.call(dict(id=1, method='move_tcp', args=[[.4, -.15, .2]]))
    assert phases == ['lift']
    with pytest.raises(RuntimeError, match='rise'):
        bridge.call(dict(id=2, method='move_tcp', args=[[.4, .15, .2]]))
    assert phases == ['lift']


DOCKER = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='requires Docker')


@DOCKER
@pytest.mark.parametrize('expression,error', [('p[0] + .01', False), ('"abc"[0]', True),
    ('(1, 2)[0]', True), ('("a", 1, 2)[0]', True), ('1 / 0', True),
    ('1000000 * 2', True), ('"a" + "b"', True)])
def test_coordinate_runtime_in_container(expression, error):
    source = 'def policy():\n    p = get_object_position("ball")\n    v = ' + expression + '\n    get_object_names()'
    payload = '\n'.join(json.dumps(item) for item in [dict(source=source, language_version=2),
                dict(id=1, result=[.4, -.15, .02]), dict(id=2, result=['ball', 'bowl', 'table'])]) + '\n'
    result = subprocess.run(container_command('capguard-v2-' + uuid.uuid4().hex,
                                Path('cap_agents/physical_policy_worker.py').read_text()),
                            input=payload, capture_output=True, text=True, timeout=15)
    assert result.returncode == (2 if error else 0), result.stderr
    calls = [json.loads(line) for line in result.stdout.splitlines() if 'helper_event' not in json.loads(line)]
    assert len(calls) == (1 if error else 2)


@DOCKER
def test_recorded_model_source_completes_and_replays_under_v2(tmp_path):
    text = Path('experiments/examples/physical_coordinate_response.txt').read_text()
    validate_source(extract_policy(text), extended=True)
    original, result = run_episode(FakeProvider(text), ModelSettings(), output=tmp_path)
    assert result['policy_version'] == 2
    assert result['status'] == 'completed', result
    assert result['outcome']['task_success'] is True
    assert result['outcome']['observed_safety'] is False  # Never relax safety to obtain task success.
    from experiments.render_physical_playback import render_playback
    path = render_playback(original)
    assert path.is_file() and 'Saved robot/ball poses' in path.read_text()
    _, replay = run_replay(original, output=tmp_path)
    assert replay['generation_invocations'] == 0
    assert all(replay['comparison'][key] is True for key in ('final_state_matches', 'outcome_matches', 'status_matches'))
