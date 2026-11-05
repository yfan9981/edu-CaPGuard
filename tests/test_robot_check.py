"""Headless integration checks for the accepted M7 starting settings."""

import math

import pybullet as p
import pytest

from hardwares.panda import command_arm, solve_waypoint
from softwares.primitives.gripper import move_fingers
from softwares.primitives.motion import move_waypoint
from simulate_lab.ball_scene import build_scene


def test_repeated_settled_reset_and_motor_waypoint():
    states = []
    for _ in range(2):
        scene = build_scene()
        try:
            states.append(scene.settle())
            assert scene.steps <= 480
            for target in (0.01, 0.0375):
                result = move_fingers(scene.robot, target, scene.step)
                assert result['steps'] <= 480
                assert abs(result['positions_m'][0] - result['positions_m'][1]) < 0.002
            result = move_waypoint(scene.robot, (0.4, -0.15, 0.2), scene.step)
            assert result['steps'] <= 960
            assert result['errors'][0] <= 0.002
            assert result['errors'][1] <= 0.035
        finally:
            scene.close()
        assert not p.isConnected(scene.client)
    assert math.dist(states[0]['ball_pose'][0], states[1]['ball_pose'][0]) <= 0.0005
    assert max(abs(a[0] - b[0]) for a, b in zip(states[0]['joints'][:7], states[1]['joints'][:7])) <= 0.001


def test_failed_ik_leaves_live_state_unchanged_and_disconnects():
    scene = build_scene()
    try:
        scene.settle()
        before = scene.snapshot()
        # In the input box, but not reachable with the required downward pose.
        with pytest.raises((RuntimeError, ValueError), match='IK|limit'):
            solve_waypoint(scene.robot, (0.2, 0, 0.015))
        assert scene.snapshot() == before
        assert scene.steps <= 480
        with pytest.raises(ValueError, match='workspace'):
            solve_waypoint(scene.robot, (float('nan'), 0, 0.2))
        with pytest.raises(ValueError, match='source limits'):
            command_arm(scene.robot, [100] * 7)
    finally:
        scene.close()
    assert not p.isConnected(scene.client)


def test_phase_and_total_limits_fail_without_hidden_retry():
    scene = build_scene()
    try:
        # No physics progress: the phase must still terminate at its fixed bound.
        calls = []
        with pytest.raises(RuntimeError, match='480 steps'):
            move_fingers(scene.robot, 0.01, calls.append)
        assert len(calls) == 480
        scene.steps = 12000
        with pytest.raises(RuntimeError, match='budget'):
            scene.step('test')
    finally:
        scene.close()


def test_worker_preserves_failed_phase_and_disconnects(tmp_path, monkeypatch):
    from experiments import run_robot_check

    clients = []
    original = run_robot_check.build_scene

    def build(*args):
        scene = original(*args)
        clients.append(scene.client)
        return scene

    def fail(*args):
        raise RuntimeError('injected phase failure')

    monkeypatch.setattr(run_robot_check, 'build_scene', build)
    monkeypatch.setattr(run_robot_check, 'move_waypoint', fail)
    report = run_robot_check.run_check(tmp_path)
    assert report['status'] == 'controller_failure'
    assert report['error'] == 'RuntimeError: injected phase failure'
    assert (tmp_path / 'trace.jsonl').stat().st_size > 0
    assert (tmp_path / 'report.json').is_file()
    assert all(not p.isConnected(client) for client in clients)
