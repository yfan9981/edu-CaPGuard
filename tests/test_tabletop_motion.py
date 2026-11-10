"""Fixed profile controls and common budgets, without model calls."""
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


def test_subgoals_share_one_budget(monkeypatch):
    import softwares.primitives.tabletop_motion as module
    scene=build_task_scene(load_scene_specs(),'O01')
    try:
        # Synthetic control responses force a multi-goal operation to consume its
        # budget; the profile must not allocate 960 fresh steps to each subgoal.
        monkeypatch.setattr(module,'_solve_tabletop',lambda *args:(0,)*7)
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
            move_tabletop(scene.robot,[.5,0,.2],step,cartesian_transfer=True)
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
