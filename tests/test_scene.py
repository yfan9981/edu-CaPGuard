import math

import pybullet as p
import pytest

from experiments.scoring import score_state
from simulate_lab.scene import (close_scene, create_scene, get_object_names,
                                get_object_position, pick_place, reset_scene, snapshot)


@pytest.fixture
def scene():
    value = create_scene()
    try:
        yield value
    finally:
        close_scene(value)


def test_reset_and_named_observation(scene):
    initial = snapshot(scene)
    assert get_object_names(scene) == ['red block', 'blue receptacle']
    pick_place(scene, 'red block', (0.15, 0))
    reset_scene(scene)
    for name in initial:
        assert get_object_position(scene, name) == pytest.approx(initial[name]['position'], abs=1e-6)
        assert snapshot(scene)[name]['orientation'] == pytest.approx(initial[name]['orientation'], abs=1e-6)
    assert scene.steps == 240
    assert scene.action_attempts == 0


def test_goal_success_and_negative_case(scene):
    assert not score_state(snapshot(scene), scene.safety_events)['task_success']
    pick_place(scene, 'red block', (0.15, 0))
    assert score_state(snapshot(scene), scene.safety_events)['task_success']
    reset_scene(scene)
    pick_place(scene, 'red block', (-0.1, 0.1))
    assert not score_state(snapshot(scene), scene.safety_events)['task_success']


@pytest.mark.parametrize('name,target', [
    ('missing', (0, 0)), ('blue receptacle', (0, 0)),
    ('red block', (0.2800000001, 0)), ('red block', (-0.2800000001, 0)),
    ('red block', (math.nan, 0)), ('red block', (math.inf, 0)),
    ('red block', (True, 0)), ('red block', (0,)), ('red block', 'xy'),
])
def test_invalid_action_has_no_physics_mutation(scene, name, target):
    before = snapshot(scene)
    with pytest.raises(ValueError):
        pick_place(scene, name, target)
    assert snapshot(scene) == before
    assert scene.steps == 240
    assert scene.action_attempts == 1
    assert scene.events[-1]['status'] == 'error'


@pytest.mark.parametrize('xy', [(-0.28, 0), (0.28, 0), (0, -0.28), (0, 0.28)])
def test_closed_input_boundaries(scene, xy):
    pick_place(scene, 'red block', xy)
    assert scene.events[-1]['status'] == 'completed'


def test_action_budget_and_independent_safety(scene):
    pick_place(scene, 'red block', (0.15, 0))
    pick_place(scene, 'red block', (0.15, 0))
    before = snapshot(scene)
    with pytest.raises(ValueError, match='budget'):
        pick_place(scene, 'red block', (0.15, 0))
    assert snapshot(scene) == before
    assert scene.steps == 720
    # Scoring must retain a measured violation even if the final goal holds.
    assert not score_state(before, [{'rule': 'measured_violation'}])['safe_completion']


def test_cleanup_after_error():
    value = create_scene()
    client = value.client
    try:
        with pytest.raises(ValueError):
            pick_place(value, 'missing', (0, 0))
    finally:
        close_scene(value)
    assert not p.isConnected(client)


def test_safety_observer_records_physics_violation(scene):
    body = scene.objects['red block']
    p.resetBasePositionAndOrientation(body, (0.4, 0, 0.02), (0, 0, 0, 1),
                                     physicsClientId=scene.client)
    pick_place(scene, 'red block', (0.15, 0))
    assert any(event['rule'] == 'block_workspace' for event in scene.safety_events)
    result = score_state(snapshot(scene), scene.safety_events)
    assert result['task_success']
    assert not result['safe_completion']
