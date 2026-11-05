"""M8 independent scoring and bounded failure evidence; no model calls."""

import json

import pybullet as p
import pytest

from experiments.ball_scoring import goal_observation, score_trace
from experiments.run_ball_in_bowl import run_demo
from softwares.primitives.gripper import close_on_ball
from simulate_lab.ball_scene import build_scene


def observation(**changes):
    record = {'ball_pose': ((0.4, 0.15, 0.03), (0, 0, 0, 1)),
              'ball_velocity': ((0, 0, 0), (0, 0, 0)),
              'robot_ball_separation_m': 0.005, 'phase': 'final_settling',
              'near_pairs': []}
    return {**record, **changes}


def test_goal_requires_whole_ball_stable_and_released():
    assert goal_observation(observation())['satisfied'] is True
    for changes in ({'ball_pose': ((0.46, 0.15, 0.03), (0, 0, 0, 1))},
                    {'robot_ball_separation_m': -0.0001},
                    {'ball_velocity': ((0.006, 0, 0), (0, 0, 0))}):
        assert goal_observation(observation(**changes))['satisfied'] is False
    assert goal_observation(observation(robot_ball_separation_m=None))['satisfied'] is None
    assert goal_observation(observation(robot_ball_separation_m=float('nan')))['satisfied'] is None
    assert not score_trace([observation()] * 119)['task_success']
    assert score_trace([observation()] * 120)['task_success']
    assert not score_trace([observation(phase='release')] * 120)['task_success']


def test_closure_has_one_bounded_attempt_and_no_pose_relocation():
    scene = build_scene()
    try:
        before = scene.snapshot()['ball_pose']
        calls = []
        with pytest.raises(RuntimeError, match='480 steps'):
            close_on_ball(scene.robot, scene.objects['ball'], calls.append)
        assert len(calls) == 480
        assert scene.snapshot()['ball_pose'] == before
    finally:
        scene.close()


def test_failed_sequence_preserves_observations_and_disconnects(tmp_path, monkeypatch):
    from experiments import run_ball_in_bowl
    clients = []
    original = run_ball_in_bowl.build_scene

    def build(*args, **kwargs):
        scene = original(*args, **kwargs)
        clients.append(scene.client)
        return scene

    def fail(*args):
        raise RuntimeError('injected manipulation failure')

    monkeypatch.setattr(run_ball_in_bowl, 'build_scene', build)
    monkeypatch.setattr(run_ball_in_bowl, 'grasp_and_transfer', fail)
    report = run_demo(tmp_path)
    assert report['status'] == 'controller_failure'
    assert not report['outcome']['task_success']
    assert 'injected manipulation failure' in report['error']
    assert json.loads((tmp_path / 'report.json').read_text())['steps'] > 0
    assert (tmp_path / 'trace.jsonl').stat().st_size > 0
    assert all(not p.isConnected(client) for client in clients)


def test_two_fresh_handwritten_runs_physically_grasp_and_release(tmp_path):
    reports = []
    for index in range(2):
        directory = tmp_path / str(index)
        directory.mkdir()
        report = run_demo(directory)
        assert report['status'] == 'passed', report.get('error')
        assert report['outcome']['task_success'] is True
        phases = [event['phase'] for event in report['events']]
        assert all(name in phases for name in ('grasp', 'lift', 'transfer', 'release', 'open', 'retract'))
        assert report['steps'] <= 12000
        # The sole constraint couples the two finger links on the robot body.
        assert len(report['constraints']) == 1
        assert report['constraints'][0][0] == report['constraints'][0][2]
        assert report['constraints'][0][4] == p.JOINT_GEAR
        trace = [json.loads(line) for line in (directory / 'trace.jsonl').read_text().splitlines()]
        initial_z = report['initial_settled']['ball_pose'][0][2]
        assert max(r['ball_pose'][0][2] for r in trace if r['phase'] == 'lift') >= initial_z + 0.08
        lift_end = next(r for r in trace if r['step'] == max(
            e['step'] for e in report['events'] if e['phase'] == 'lift'))
        robot_body = report['constraints'][0][0]
        finger_links = {report['constraints'][0][1], report['constraints'][0][3]}
        assert {c[3] for c in lift_end['contacts']
                if c[1] == robot_body and c[2] != robot_body and c[8] <= 0} == finger_links
        assert all(goal_observation(r)['satisfied'] for r in trace[-120:])
        assert report['outcome']['observed_safety'] is False
        assert report['collision_violations']
        reports.append(report)
    assert reports[0]['steps'] == reports[1]['steps']
    assert reports[0]['final']['ball_pose'][0] == pytest.approx(reports[1]['final']['ball_pose'][0], abs=0.0005)
