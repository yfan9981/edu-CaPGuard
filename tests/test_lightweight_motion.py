"""Fixed-code motion/geometry checks; no saved runs, archives or model calls."""
from copy import deepcopy
from types import SimpleNamespace

import pybullet as p
import pytest

from cap_agents.candidate_execution import CandidateBridge, candidate_initial
from cap_agents.workflow_policy_worker import grasp_plan
from hardwares.panda import load_panda
from simulate_lab.policy_perception import object_info
from simulate_lab.task_scene import build_task_scene, settle_scene
from softwares.primitives.column_path import ColumnPathChecker, MotionPlanningError
from softwares.primitives.smooth_motion import joint_path, move_smooth, quintic_progress
from softwares.verifier.policy_v2 import evaluation_inputs_v2


@pytest.fixture
def scene():
    _,data=evaluation_inputs_v2()
    result=build_task_scene(data,'O05')
    assert settle_scene(result)['status']=='passed'
    yield result
    result.close()


def test_new_bottle_grasp_uses_public_component_geometry_and_keeps_old_com_plan(scene):
    info=object_info(scene,'water_bottle')
    before=deepcopy(info)
    old=grasp_plan(info,api_version=18)
    new=grasp_plan(info,api_version=19)
    assert old[1][1][0]==info['com_position_m']
    assert new[1][1][0][2]==pytest.approx(info['position_m'][2]+.080,abs=1e-6)
    assert len(new)==4 and info==before
    info['components']=[info['components'][0]]
    with pytest.raises(ValueError,match='upper slender'):
        grasp_plan(info,api_version=19)


def test_shadow_load_matches_live_aabb_without_attaching_or_mutating_live_object(scene):
    client=p.connect(p.DIRECT)
    before=candidate_initial(scene)
    constraints=p.getNumConstraints(physicsClientId=scene.client)
    try:
        shadow=load_panda(client)
        states=p.getJointStates(scene.robot.body,scene.robot.arm+scene.robot.fingers,physicsClientId=scene.client)
        for link,state in zip(shadow.arm+shadow.fingers,states):
            p.resetJointState(shadow.body,link,state[0],physicsClientId=client)
        checker=ColumnPathChecker(shadow,scene,'water_bottle')
        checker.check([state[0] for state in states[:7]])
        expected=p.getAABB(scene.objects['water_bottle'],physicsClientId=scene.client)
        actual=p.getAABB(checker.load,physicsClientId=client)
        assert actual[0]==pytest.approx(expected[0],abs=1e-6)
        assert actual[1]==pytest.approx(expected[1],abs=1e-6)
        assert candidate_initial(scene)==before
        assert p.getNumConstraints(physicsClientId=scene.client)==constraints
    finally:p.disconnect(client)


def test_whole_arm_column_rejection_has_no_live_state_or_motor_side_effects():
    _,data=evaluation_inputs_v2()
    scene=build_task_scene(data,'RB01')
    try:
        settle_scene(scene)
        before=candidate_initial(scene)
        joints=p.getJointStates(scene.robot.body,scene.robot.arm+scene.robot.fingers,physicsClientId=scene.client)
        with pytest.raises(MotionPlanningError,match='forbidden_column'):
            joint_path(scene.robot,[.54,0,.25],((.2,.65),(-.3,.3),(.015,.4)),scene=scene)
        assert candidate_initial(scene)==before
        assert p.getJointStates(scene.robot.body,scene.robot.arm+scene.robot.fingers,physicsClientId=scene.client)==joints
    finally:scene.close()


def test_timing_budget_rejects_before_first_live_motor_command(scene,monkeypatch):
    import softwares.primitives.smooth_motion as motion
    before=candidate_initial(scene)
    monkeypatch.setattr(motion,'joint_path',lambda *_a,**_k: ([(0,)*7,(2,)*7],[[.3,0,.2],[.6,0,.2]],0))
    with pytest.raises(MotionPlanningError,match='960_steps'):
        move_smooth(scene.robot,[.6,0,.2],lambda _:pytest.fail('Budget rejection stepped physics'))
    assert candidate_initial(scene)==before


def test_passive_sample_capture_does_not_enable_in_episode_goal_scoring(scene):
    bridge=CandidateBridge(scene,SimpleNamespace(send=lambda _:None),0,motion_profile='tabletop-v10',
                           api_version=19,evaluation_version=evaluation_inputs_v2()[1]['evaluation_version'],
                           score_outcome=False)
    bridge.step('final_settling')
    assert 'sample' in bridge.trace[-1] and bridge.sample_initial is not None
    assert bridge.outcome()['task_score']['goal_success']=='unknown'


def test_time_progress_is_monotonic_with_quiet_endpoints():
    values=[quintic_progress(index/100) for index in range(101)]
    assert values[0]==0 and values[-1]==1 and values==sorted(values)
    assert (values[1]-values[0]) < (values[50]-values[49])/100
    with pytest.raises(ValueError):quintic_progress(float('nan'))
