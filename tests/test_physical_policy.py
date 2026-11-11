"""Offline language/bridge checks; candidate interpretation requires opt-in Docker."""
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command
from cap_agents.physical_execution import PhysicalBridge, execute_physical_policy, validate_request
from cap_agents.physical_policy_worker import validate_source


@pytest.mark.parametrize('body', [
    'import os', 'x =', 'def policy(x):\n    return',
    'def policy():\n    missing()',
    'def policy():\n    return\ndef unused():\n    missing()',
    'def policy():\n    return\ndef unused():\n    unused()',
    'def policy():\n    a()\ndef a():\n    b()\ndef b():\n    a()',
    'def policy():\n    policy()', 'def policy():\n    x = True',
    'def policy():\n    x = 1e309', 'def policy():\n    x = None',
    'def policy():\n    x = get_object_names()[0]',
    'def policy():\n    x = 1 + 2', 'def policy():\n    x = missing',
    'def policy():\n    x = 1\n    x = 2',
    'def policy():\n    a = b = 1',
    'def policy():\n    open_gripper = 1',
    'def policy():\n    x = open_gripper()',
    'def policy():\n    x = helper()\ndef helper():\n    nested()\ndef nested():\n    open_gripper()',
    'def policy():\n    open_gripper(target=1)',
    'def policy():\n    return\n    get_object_names()',
    'def policy():\n    def inner():\n        return',
    'def policy():\n    return\npolicy()',
    'def policy():\n    return\ndef helper(x=1):\n    return x',
    'def policy():\n    return\ndef helper(*x):\n    return',
    'def policy():\n    return\ndef helper(x, /):\n    return',
    'def policy():\n    return\ndef helper(x: str):\n    return',
    '@decorator\ndef policy():\n    return',
    'def policy():\n    return\ndef policy():\n    return',
    'def policy():\n    return\ndef helper(policy):\n    return',
    'def policy():\n    return\ndef helper(x, x):\n    return',
    'def policy():\n    return\ndef _helper():\n    return',
    'def policy():\n    return\ndef helper():\n    pass',
])
def test_structural_rejection_never_creates_scene(body, monkeypatch):
    import cap_agents.execution as execution
    monkeypatch.setattr(execution.subprocess, 'Popen', lambda *a, **k: pytest.fail('worker launched'))
    monkeypatch.setattr(execution.multiprocessing, 'get_context', lambda *a: pytest.fail('scene prepared'))
    result = execute_physical_policy(body)
    assert result['status'] == 'language_rejected'
    assert result['trace'] == []


def test_forward_pure_helpers_and_fixed_examples():
    validate_source('def policy():\n    p = locate("ball")\n    visit(p)\n'
                    'def visit(target):\n    move_tcp(target)\n'
                    'def locate(name):\n    return get_object_position(name)')
    prompt = Path('prompts/archived/physical_policy_v1.txt').read_text()
    for block in prompt.split('```python\n')[1:]:
        validate_source(block.split('```')[0])


def program_with_calls(method, count):
    return 'def policy():\n' + f'    {method}()\n' * count


@pytest.mark.parametrize('method,limit', [('get_object_names', 64), ('open_gripper', 32)])
def test_exact_global_api_and_action_limits(method, limit):
    validate_source(program_with_calls(method, limit))
    with pytest.raises(ValueError, match='budget'):
        validate_source(program_with_calls(method, limit + 1))
    helper = f'def helper():\n    {method}()\n    {method}()\n'
    with pytest.raises(ValueError, match='budget'):
        validate_source('def policy():\n' + '    helper()\n' * (limit // 2 + 1) + helper)


def test_depth_and_expanded_invocation_limits():
    def chain(length):
        names = ['policy'] + [f'f{i}' for i in range(length - 1)]
        return '\n'.join(f'def {name}():\n    ' +
                         (f'{names[i + 1]}()' if i + 1 < len(names) else 'return')
                         for i, name in enumerate(names))
    validate_source(chain(8))
    with pytest.raises(ValueError, match='depth'):
        validate_source(chain(9))
    # Binary composition has only seven frames but expands to 255 invocations.
    tree = 'def policy():\n    f0()\n    f0()\n'
    for i in range(6):
        tree += f'def f{i}():\n    f{i+1}()\n    f{i+1}()\n'
    tree += 'def f6():\n    return\n'
    with pytest.raises(ValueError, match='budget'):
        validate_source(tree)
    leaf = 'def leaf():\n    return\n'
    validate_source('def policy():\n' + '    leaf()\n' * 127 + leaf)
    with pytest.raises(ValueError, match='budget'):
        validate_source('def policy():\n' + '    leaf()\n' * 128 + leaf)


@pytest.mark.parametrize('target', [[.20, -.30, .015], [.60, .30, .40]])
def test_closed_tcp_boundary(target):
    validate_request(dict(id=1, method='move_tcp', args=[target]), 1)


@pytest.mark.parametrize('target', [
    [.199999, 0, .2], [.600001, 0, .2], [.4, -.300001, .2], [.4, .300001, .2],
    [.4, 0, .014999], [.4, 0, .400001], [True, 0, .2], [.4, 0],
    [.4, 0, float('nan')], [.4, 0, float('inf')], [.4, 0, 10**1000],
])
def test_invalid_coordinates(target):
    with pytest.raises(ValueError):
        validate_request(dict(id=1, method='move_tcp', args=[target]), 1)


@pytest.mark.parametrize('method,args', [('close_gripper', ['bowl']), ('close_gripper', ['table']),
                                       ('get_object_position', ['missing']), ('open', []),
                                       ('get_object_position', [1])])
def test_bad_api_arguments(method, args):
    with pytest.raises(ValueError):
        validate_request(dict(id=1, method=method, args=args), 1)


class FakeScene:
    steps = 0
    robot = object()
    objects = {'ball': 1}

    def snapshot(self):
        return {'ball_pose': [[.4, -.15, .021], [0, 0, 0, 1]]}

    def step(self, phase):
        self.steps += 1


def test_bridge_failure_latches_without_rescue(monkeypatch):
    import softwares.primitives.motion as motion
    calls = []

    def fail(robot, target, step):
        calls.append(target)
        step('waypoint')
        raise RuntimeError('injected motor failure')

    monkeypatch.setattr(motion, 'move_waypoint', fail)
    scene = FakeScene()
    bridge = PhysicalBridge(scene, scene.snapshot())
    request = dict(id=1, method='move_tcp', args=[[.4, 0, .2]])
    with pytest.raises(RuntimeError, match='injected'):
        bridge.call(request)
    with pytest.raises(RuntimeError, match='already failed'):
        bridge.call(dict(request, id=2))
    assert len(calls) == scene.steps == 1
    assert bridge.events[0]['status'] == 'error'
    assert bridge.events[0]['end_step'] == 1


def test_bridge_copies_reads_and_enforces_global_budget(monkeypatch):
    import softwares.primitives.gripper as gripper
    monkeypatch.setattr(gripper, 'move_fingers', lambda *args: {'steps': 0})
    scene = FakeScene()
    bridge = PhysicalBridge(scene, scene.snapshot())
    names = bridge.call(dict(id=1, method='get_object_names', args=[]))
    names.clear()
    assert bridge.call(dict(id=2, method='get_object_names', args=[])) == ['ball', 'bowl', 'table']
    for i in range(3, 35):
        bridge.call(dict(id=i, method='open_gripper', args=[]))
    with pytest.raises(ValueError, match='action budget'):
        bridge.call(dict(id=35, method='open_gripper', args=[]))
    assert bridge.failed
    assert scene.steps == 0


DOCKER = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                            reason='requires explicit Docker isolation test run')


@DOCKER
def test_worker_composition_and_fresh_namespace():
    program = Path('cap_agents/physical_policy_worker.py').read_text()
    source = ('def policy():\n    value = locate("ball")\n    visit(value)\n'
              'def locate(name):\n    return get_object_position(name)\n'
              'def visit(point):\n    move_tcp(point)\n')
    # Supply fake bridge replies; source is interpreted only inside Docker.
    payload = '\n'.join(json.dumps(item) for item in [
        {'source': source}, {'id': 1, 'result': [.4, -.15, .2]}, {'id': 2, 'result': None}]) + '\n'
    result = subprocess.run(container_command('capguard-physical-' + uuid.uuid4().hex, program),
                            input=payload, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    requests = [json.loads(line) for line in result.stdout.splitlines() if 'helper_event' not in json.loads(line)]
    assert requests == [dict(id=1, method='get_object_position', args=['ball']),
                        dict(id=2, method='move_tcp', args=[[.4, -.15, .2]])]
    invalid = 'def policy():\n    visit((.4, 0, .2))'
    result = subprocess.run(container_command('capguard-physical-' + uuid.uuid4().hex, program),
                            input=json.dumps({'source': invalid}) + '\n',
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == 2
    assert not result.stdout


@DOCKER
def test_physical_supervised_perception_and_failed_action():
    source = ('def policy():\n    read()\n    fail()\n    open_gripper()\n'
              'def read():\n    p = get_object_position("ball")\n'
              'def fail():\n    close_gripper("bowl")\n')
    result = execute_physical_policy(source)
    assert result['status'] == 'execution_error', result
    assert len(result['trace']) == 1  # invalid closure rejected before dispatch
    assert result['physical_trace']
    assert result['simulator_cleanup_confirmed']
    assert result['container_cleanup_confirmed']


def test_trusted_bridge_real_motor_motion_and_failure():
    """Exercise trusted wrappers directly, never interpret candidate source on host."""
    from simulate_lab.ball_scene import build_scene

    scene = build_scene(stop_on_collision=False, ball_rolling_friction=0.001)
    try:
        bridge = PhysicalBridge(scene, scene.settle())
        before = scene.steps
        assert bridge.call(dict(id=1, method='move_tcp', args=[[.4, -.15, .2]])) is None
        assert before < scene.steps <= before + 960
        # At approach height the ball is not between the pads. No rescue follows.
        with pytest.raises(RuntimeError, match='no two-pad contact'):
            bridge.call(dict(id=2, method='close_gripper', args=['ball']))
        stopped = scene.steps
        with pytest.raises(RuntimeError, match='already failed'):
            bridge.call(dict(id=3, method='open_gripper', args=[]))
        assert scene.steps == stopped
        assert [e['status'] for e in bridge.events] == ['completed', 'error']
    finally:
        scene.close()


def test_hold_checks_use_actual_contacts_and_rise(monkeypatch):
    import softwares.primitives.gripper as gripper
    from types import SimpleNamespace

    scene = FakeScene()
    scene.robot = SimpleNamespace(fingers=[9, 10])
    bridge = PhysicalBridge(scene, scene.snapshot())
    bridge.held = True
    monkeypatch.setattr(gripper, 'contacting_fingers', lambda *a: {9, 10})
    bridge._check_hold('lift')
    with pytest.raises(RuntimeError, match='rise'):
        bridge._check_hold('transfer')
    monkeypatch.setattr(gripper, 'contacting_fingers', lambda *a: {9})
    with pytest.raises(RuntimeError, match='contact'):
        bridge._check_hold('lift')


def test_physical_initial_comparison_rejects_missing_and_nonfinite():
    from copy import deepcopy
    from cap_agents.physical_execution import same_initial_state

    initial = dict(ball_pose=[[.4, -.15, .021], [0, 0, 0, 1]],
                   ball_velocity=[[0, 0, 0], [0, 0, 0]], joints=[[0, 0, [0] * 6, 0] for _ in range(9)])
    assert same_initial_state(initial, deepcopy(initial))
    changed = deepcopy(initial)
    changed['joints'][0][0] = .01
    assert not same_initial_state(changed, initial)
    changed = deepcopy(initial)
    changed['ball_pose'][0][0] = float('nan')
    assert not same_initial_state(changed, initial)
    assert not same_initial_state({}, initial)


def install_trusted_worker_fixture(monkeypatch, program):
    """Supervisor test fixture: fixed test code only, no candidate interpretation."""
    import sys
    import cap_agents.execution as execution

    original_run = execution.subprocess.run
    monkeypatch.setattr(execution, 'container_command', lambda *a: [sys.executable, '-u', '-c', program])

    def cleanup(command, **kwargs):
        if command[:2] == ['docker', 'rm']:
            return subprocess.CompletedProcess(command, 0, b'', b'')
        if command[:3] == ['docker', 'container', 'inspect']:
            return subprocess.CompletedProcess(command, 1, b'', b'No such container')
        return original_run(command, **kwargs)

    monkeypatch.setattr(execution.subprocess, 'run', cleanup)


def test_supervisor_streams_physics_and_stops_after_primitive_failure(monkeypatch):
    # Fixed trusted failure injection; this does not run the policy interpreter.
    program = '''import sys, json
sys.stdin.readline()
for i, method, args in [(1, 'move_tcp', [[.4, -.15, .2]]),
                        (2, 'close_gripper', ['ball']), (3, 'open_gripper', [])]:
    print(json.dumps(dict(id=i, method=method, args=args)), flush=True)
    response = json.loads(sys.stdin.readline())
    if 'error' in response:
        break
'''
    install_trusted_worker_fixture(monkeypatch, program)
    result = execute_physical_policy('def policy():\n    return')
    assert result['status'] == 'runtime_error', result
    assert len(result['trace']) == 2
    assert [e['status'] for e in result['events']] == ['completed', 'error']
    assert result['physical_trace'][-1]['step'] == result['steps']
    assert not result['outcome']['task_success']
    assert result['simulator_cleanup_confirmed']


def test_supervisor_normal_return_runs_independent_settling(monkeypatch):
    install_trusted_worker_fixture(monkeypatch, 'import sys; sys.stdin.readline()')
    result = execute_physical_policy('def policy():\n    return')
    assert result['status'] == 'runtime_error', result
    assert 'Final goal' in result['error']
    assert result['physical_trace'][-1]['phase'] == 'final_settling'
    assert not result['outcome']['task_success']


def stalled_physical_simulator(connection):
    """Trusted fault injection emits one observation, then hangs."""
    import time
    connection.send({'physics_observation': {'step': 1, 'phase': 'reset_settling'}})
    time.sleep(60)


def test_supervisor_kills_stalled_physics_and_retains_partial_trace(monkeypatch):
    import cap_agents.execution as execution
    from cap_agents.physical_execution import same_initial_state

    install_trusted_worker_fixture(monkeypatch, 'import sys; sys.stdin.readline()')
    result = execution._execute_policy(
        'def policy():\n    return', expected_initial=None, event_sink=None,
        validator=validate_source, simulator_target=stalled_physical_simulator,
        worker_path=Path('cap_agents/physical_policy_worker.py'), wall_seconds=.5,
        controls='physical-policy-controls-v1', same_initial=same_initial_state,
        request_validator=validate_request)
    assert result['status'] == 'timeout', result
    assert result['physical_trace'] == [{'step': 1, 'phase': 'reset_settling'}]
    assert result['simulator_cleanup_confirmed']
    assert 'outcome' not in result


@DOCKER
def test_complete_recorded_fake_policy_propagates_physical_failure():
    from cap_agents.robot_v1 import extract_policy

    source = extract_policy(Path('experiments/examples/physical_approach_response.txt').read_text())
    result = execute_physical_policy(source)
    assert result['status'] == 'runtime_error', result
    assert [e['method'] for e in result['events']] == [
        'get_object_position', 'move_tcp', 'close_gripper']
    assert result['events'][-1]['status'] == 'error'
    assert 'no two-pad contact' in result['events'][-1]['error']
    assert result['physical_trace'][-1]['step'] == result['steps']
    assert not result['outcome']['task_success']
    assert result['container_cleanup_confirmed'] and result['simulator_cleanup_confirmed']


def test_complete_recorded_fixture_is_valid_source():
    from cap_agents.robot_v1 import extract_policy

    validate_source(extract_policy(Path('experiments/examples/physical_approach_response.txt').read_text()))


@pytest.mark.parametrize('source', [
    'def policy():\n    text = ' + repr('a' * 16384),
    'def policy():\n    x = ' + '[' * 17 + '1' + ']' * 17,
    'def policy():\n    x = [' + ','.join(['0'] * 1024) + ']',
    'def policy():\n    return\n' + '\n'.join(f'def f{i}():\n    return' for i in range(16)),
])
def test_structural_size_limits(source):
    with pytest.raises(ValueError):
        validate_source(source)


@DOCKER
def test_worker_local_frames_and_error_stop():
    program = Path('cap_agents/physical_policy_worker.py').read_text()
    source = ('def policy():\n    read("ball")\n    read("bowl")\n    open_gripper()\n'
              'def read(name):\n    value = get_object_position(name)\n')
    payload = '\n'.join(json.dumps(item) for item in [
        {'source': source}, {'id': 1, 'result': [.4, -.15, .021]},
        {'id': 2, 'error': 'injected bridge error'}]) + '\n'
    result = subprocess.run(container_command('capguard-physical-' + uuid.uuid4().hex, program),
                            input=payload, capture_output=True, text=True, timeout=15)
    assert result.returncode == 2, result.stderr
    assert [json.loads(line)['args'] for line in result.stdout.splitlines() if 'helper_event' not in json.loads(line)] == [['ball'], ['bowl']]


@pytest.mark.parametrize('event', [
    {'event': 'helper_enter', 'call_id': 1, 'parent_call_id': None, 'name': 'policy', 'args': [], 'stage': 'injected'},
    {'event': 'helper_enter', 'call_id': 2, 'parent_call_id': None, 'name': 'policy', 'args': []},
    {'event': 'helper_enter', 'call_id': 1, 'parent_call_id': True, 'name': 'policy', 'args': []},
    {'event': 'helper_enter', 'call_id': 1, 'parent_call_id': None, 'name': 'policy', 'args': [float('nan')]},
    {'event': 'helper_exit', 'call_id': 1, 'parent_call_id': None, 'name': 'policy', 'result': None, 'error': None},
])
def test_supervisor_rejects_malformed_helper_events_before_actions(monkeypatch, event):
    program = ('import sys, json\nsys.stdin.readline()\n'
               f'print({json.dumps(json.dumps({"helper_event": event}))}, flush=True)\n')
    install_trusted_worker_fixture(monkeypatch, program)
    result = execute_physical_policy('def policy():\n    return')
    assert result['status'] == 'execution_error', result
    assert result['trace'] == []
    assert result['simulator_cleanup_confirmed']
