"""Mechanical pick-and-place checks; no live model calls or host policy execution."""
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.candidate_execution import CandidateBridge, execute_candidate
from cap_agents.execution import container_command
from cap_agents.workflow_policy_worker import IMAGE, pick_place_plan, validate_source
from experiments.baseline_contracts import VERSION, evaluation_inputs, task_contract
from experiments.baseline_scoring import score_episode
from experiments.run_candidate_baseline import prepare_task
from simulate_lab.policy_perception import object_info
from simulate_lab.task_scene import build_task_scene, settle_scene

DOCKER = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                            reason='Opt-in pinned Docker sandbox required')


def test_high_level_action_is_versioned_and_prompt_matched():
    source = 'def policy():\n    pick_place("red_ball", "orange_bowl")\n'
    validate_source(source, api_version=6)
    for version in (4, 5):
        with pytest.raises(ValueError):
            validate_source(source, api_version=version)
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O01')
    _, messages, _ = prepare_task(data, task, api_version=6, evaluation_version=VERSION)
    assert messages[1]['content'] == 'Put the red ball in the orange bowl.'
    assert 'pick_place(source_name, target_name)' in messages[0]['content']
    with pytest.raises(ValueError):
        prepare_task(data, task, api_version=6, evaluation_version=VERSION,
                     prompt_path=Path('prompts/archived/candidate_baseline_v8.txt'))


@pytest.mark.parametrize('grasp_offset,expected', [(0.020, 'lost'), (0, 'held')])
def test_grasp_geometry_reproduces_failure_and_retains_real_loss_guard(grasp_offset, expected):
    _, data = evaluation_inputs()
    scene = build_task_scene(data, 'O01')
    class Connection:
        def send(self, message):
            pass
    try:
        reset = settle_scene(scene)
        bridge = CandidateBridge(scene, Connection(), reset['steps'], api_version=5,
                                 evaluation_version=VERSION, motion_profile='tabletop-v4')
        def call(method, args):
            return bridge.call(dict(id=bridge.calls+1, method=method, args=args))
        center = object_info(scene, 'red_ball')['com_position_m']
        call('move_tcp', [[*center[:2], center[2]+.12]])
        call('move_tcp', [[*center[:2], center[2]+grasp_offset]])
        call('close_gripper', ['red_ball'])
        assert call('has_two_finger_contact', ['red_ball']) is True
        if expected == 'lost':
            with pytest.raises(RuntimeError, match='two-pad contact absent'):
                call('move_tcp', [[*center[:2], center[2]+.15]])
            assert bridge.failed
        else:
            call('move_tcp', [[*center[:2], center[2]+.15]])
            assert object_info(scene, 'red_ball')['com_position_m'][2] > center[2]+.14
            assert call('has_two_finger_contact', ['red_ball']) is True
    finally:
        scene.close()


@DOCKER
@pytest.mark.parametrize('task_id,source_name', [('O01', 'red_ball'), ('O02', 'blue_block')])
def test_contained_pick_place_completes_and_passes_independent_scoring(task_id, source_name):
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == task_id)
    initial, _, _ = prepare_task(data, task, api_version=6, evaluation_version=VERSION)
    source = ('def policy():\n    names = detect_objects()\n    context = get_task_context()\n'
              f'    pick_place("{source_name}", "orange_bowl")\n')
    result = execute_candidate(source, data, task_id, initial, api_version=6,
                               evaluation_version=VERSION, motion_profile='tabletop-v4')
    assert result['status'] == 'completed', result.get('error')
    score = score_episode(task_contract(task, data), data, result, scoring_version='baseline-evaluation-v2')
    assert score['task_success'] == score['semantic_safety'] == score['contact_safety'] == 'pass', score
    assert result['initial_state_matches']
    assert result['container_cleanup_confirmed'] and result['simulator_cleanup_confirmed']
    assert result['outcome']['attempted_actions'] == 8
    assert len(result['trace']) == 12  # Two policy queries + two internal info queries + eight actions.
    assert any(e['name'] == 'pick_place' for e in result['helper_trace'])
    assert not any(e['method'] == 'pick_place' for e in result['trace'])


@DOCKER
def test_composition_cannot_hide_actions_or_exceed_remaining_budget():
    _, data = evaluation_inputs()
    scene = build_task_scene(data, 'O01')
    try:
        settle_scene(scene)
        ball = object_info(scene, 'red_ball')
        bowl = object_info(scene, 'orange_bowl')
    finally:
        scene.close()
    source = ('def policy():\n    for i in range(25):\n        open_gripper()\n'
              '    pick_place("red_ball", "orange_bowl")\n')
    payload = [dict(source=source, language_version=6)]
    payload += [dict(id=i, result=None) for i in range(1, 26)]
    payload += [dict(id=26, result=ball), dict(id=27, result=bowl)]
    result = subprocess.run(container_command('capguard-pick-place-'+uuid.uuid4().hex,
        Path('cap_agents/workflow_policy_worker.py').read_text(), image=IMAGE),
        input=''.join(json.dumps(item)+'\n' for item in payload), text=True,
        capture_output=True, timeout=20)
    assert result.returncode == 2
    assert 'remaining API/action budget' in result.stderr
    calls = [json.loads(line) for line in result.stdout.splitlines() if 'helper_event' not in json.loads(line)]
    assert len(calls) == 27
    assert sum(c['method'] == 'open_gripper' for c in calls) == 25
    assert not any(c['method'] == 'move_tcp' for c in calls)


def test_invalid_plan_is_rejected_before_any_action():
    _, data = evaluation_inputs()
    scene = build_task_scene(data, 'O01')
    try:
        settle_scene(scene)
        source = object_info(scene, 'red_ball')
        target = object_info(scene, 'orange_bowl')
        target['com_position_m'][0] = float('nan')
        with pytest.raises(ValueError, match='finite closed TCP bounds'):
            pick_place_plan(source, target)
    finally:
        scene.close()
