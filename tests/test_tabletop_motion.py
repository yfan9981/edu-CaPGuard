"""Fixed profile controls and common budgets, without model calls."""
import math
from types import SimpleNamespace
import pybullet as p
import pytest

from simulate_lab.task_scene import build_task_scene, load_scene_specs, settle_scene
from softwares.primitives.tabletop_motion import move_tabletop, _solve_tabletop


def test_profile_reaches_approach_with_urdf_rated_motor_limits():
    scene=build_task_scene(load_scene_specs(),'O01')
    try:
        settle_scene(scene)
        calls=0
        def step(_):
            nonlocal calls
            calls+=1
            p.stepSimulation(physicsClientId=scene.client)
        result=move_tabletop(scene.robot,[.30,-.18,.15],step)
        assert result['profile']=='tabletop-v4'
        assert result['steps']==calls<=960
        assert result['errors'][0]<=.002 and result['errors'][1]<=.035
    finally:
        scene.close()


@pytest.mark.parametrize('profile', ['tabletop-v4', 'tabletop-v9'])
def test_subgoals_share_one_budget(monkeypatch, profile):
    import softwares.primitives.tabletop_motion as module
    scene=build_task_scene(load_scene_specs(),'O01')
    try:
        # Synthetic control responses force a multi-goal operation to consume its
        # budget; the profile must not allocate 960 fresh steps to each subgoal.
        monkeypatch.setattr(module,'_solve_tabletop',lambda *args,**kwargs:(0,)*7)
        monkeypatch.setattr(module,'command_arm',lambda *args:None)
        monkeypatch.setattr(module.p,'setJointMotorControl2',lambda *args,**kwargs:None)
        monkeypatch.setattr(module.p,'getLinkState',lambda *args,**kwargs:(None,)*4+((.3,0,.2),))
        monkeypatch.setattr(module.p,'getJointStates',lambda *args,**kwargs:[(0,0)]*7)
        calls=0
        def step(_):
            nonlocal calls
            calls+=1
        monkeypatch.setattr(module,'pose_errors',lambda *args:(0,0) if calls<=1 else (1,1))
        with pytest.raises(RuntimeError,match='shared 960'):
            move_tabletop(scene.robot,[.5,0,.2],step,cartesian_transfer=True,
                          held_object=True, motion_profile=profile)
        assert calls==960
    finally:
        scene.close()


def test_outside_target_does_not_advance_live_scene():
    scene=build_task_scene(load_scene_specs(),'O01')
    try:
        with pytest.raises(ValueError):
            move_tabletop(scene.robot,[.7,0,.2],lambda _:pytest.fail('invalid endpoint moved robot'))
    finally:
        scene.close()


@pytest.mark.parametrize('profile,spacing', [
    ('tabletop-v5', .002), ('tabletop-v6', .005),
    ('tabletop-v7', .003), ('tabletop-v8', .010), ('tabletop-v9', .010),
])
@pytest.mark.parametrize('target', [[.4, 0, .2], [.3, 0, .3]])
def test_versioned_held_motion_spacing_and_final_settling(monkeypatch, profile, spacing, target):
    """Both lateral and vertical held moves use versioned spacing and exact endpoints."""
    import softwares.primitives.tabletop_motion as module
    start = (.3, 0, .2)
    robot = SimpleNamespace(body=1, tool=11, client=0, arm=range(7),
                            infos={index: [0]*11 for index in range(7)})
    monkeypatch.setattr(module, '_solve_tabletop', lambda *_a, **_k: (0,)*7)
    monkeypatch.setattr(module, 'command_arm', lambda *_a: None)
    monkeypatch.setattr(module.p, 'setJointMotorControl2', lambda *_a, **_k: None)
    monkeypatch.setattr(module.p, 'getLinkState', lambda *_a, **_k: (None,)*4+(start,))
    monkeypatch.setattr(module.p, 'getJointStates', lambda *_a, **_k: [(0, 0)]*7)
    monkeypatch.setattr(module, 'pose_errors', lambda *_a: (0, 0))
    result = move_tabletop(robot, target, lambda _: None, held_object=True,
                          motion_profile=profile)
    goals = [tuple(item['target_m']) for item in result['subgoals']]
    assert len(goals) == math.ceil(math.dist(start, target)/spacing)
    assert goals[-1] == pytest.approx(target)
    assert all(math.dist(a, b) <= spacing+1e-12
               for a, b in zip([start, *goals[:-1]], goals))
    assert result['steps'] == len(goals)-1+24
    assert result['cartesian_increment_m'] == spacing


@pytest.mark.parametrize('error,accepted', [(.004, True), (.005, True), (.005001, False)])
def test_five_mm_arrival_boundary_keeps_the_existing_budget(monkeypatch, error, accepted):
    import softwares.primitives.tabletop_motion as module
    robot = SimpleNamespace(body=1, tool=11, client=0, arm=range(7),
                            infos={index: [0]*11 for index in range(7)})
    monkeypatch.setattr(module, '_solve_tabletop', lambda *_a, **_k: (0,)*7)
    monkeypatch.setattr(module, 'command_arm', lambda *_a: None)
    monkeypatch.setattr(module.p, 'setJointMotorControl2', lambda *_a, **_k: None)
    monkeypatch.setattr(module.p, 'getLinkState', lambda *_a, **_k: (None,)*4+((.3,0,.2),))
    monkeypatch.setattr(module.p, 'getJointStates', lambda *_a, **_k: [(0,0)]*7)
    monkeypatch.setattr(module, 'pose_errors', lambda *_a: (error,0))
    steps = []
    move = lambda: move_tabletop(robot, [.3,0,.2], steps.append, motion_profile='tabletop-v9')
    if accepted:
        result = move()
        assert result['position_tolerance_m'] == .005 and len(steps) == 24
    else:
        with pytest.raises(RuntimeError, match='shared 960'):
            move()
        assert len(steps) == 960
