import json
import os
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command, execute_policy, validate_request
from cap_agents.policy_worker import validate_source


@pytest.mark.parametrize('source', [
    'import os', 'while True: pass', 'x = get_object_names()[0]',
    'open(".env")', 'pick_place.__globals__', 'x = True', 'x = None',
    'x = pick_place("red block", (0, 0))',
    'pick_place("red block", pick_place("red block", (0, 0)))',
    'x = 1e309', 'x = missing', 'x = 1\nx = 2', 'a = b = 1',
    'get_object_names = 1', 'x = 1 + 2', 'get_object_names(1)',
    'get_object_position(name="red block")', 'def f(): pass', 'x =',
    'x = ' + '[' * 18 + '1' + ']' * 18,
    'get_object_names()\n' * 100,
    'x = ' + repr('a' * 16384),
])
def test_language_rejection_never_starts_execution(source):
    result = execute_policy(source)
    assert result['status'] == 'language_rejected'
    assert result['trace'] == []


def test_allowed_language():
    validate_source('names = get_object_names()\n'
                    'position = get_object_position("blue receptacle")\n'
                    'pick_place("red block", [+0.15, -0.0])')
    validate_source('name = "red block"\nxy = (0.15, 0)\npick_place(name, xy)')


@pytest.mark.parametrize('message', [
    {}, {'id': True, 'method': 'get_object_names', 'args': []},
    {'id': 2, 'method': 'get_object_names', 'args': []},
    {'id': 1, 'method': 'open', 'args': []},
    {'id': 1, 'method': 'get_object_names', 'args': [], 'extra': 0},
    {'id': 1, 'method': 'get_object_position', 'args': [3]},
    {'id': 1, 'method': 'pick_place', 'args': ['red block', [True, 0]]},
])
def test_bridge_rejects_malformed_requests(message):
    with pytest.raises(ValueError):
        validate_request(message, 1)


DOCKER = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                            reason='requires explicit Docker isolation test run')


@DOCKER
def test_container_policy_and_runtime_guards():
    result = execute_policy('names = get_object_names()\n'
                            'pick_place("red block", (0.15, 0))')
    assert result['status'] == 'completed', result
    assert result['outcome']['task_success']
    assert result['steps'] == 480
    assert result['container_cleanup_confirmed']
    result = execute_policy('pick_place("red block", (0.15, 0))\n'
                            'pick_place("missing", (0, 0))')
    assert result['status'] == 'runtime_error', result
    assert len(result['events']) == 2
    assert result['events'][0]['status'] == 'completed'
    assert result['events'][1]['status'] == 'error'
    assert result['outcome']['task_success']  # runtime failure is not rollback


@DOCKER
@pytest.mark.parametrize('program,expected', [
    ('print("not json", flush=True)', 'execution_error'),
    ('print("x" * 5000, flush=True)', 'execution_error'),
    ('import time; time.sleep(60); print(\'{"id": 1, "method": "get_object_names", "args": []}\', flush=True)', 'timeout'),
    ('import sys; sys.stderr.write("x" * 70000); sys.stderr.flush()', 'execution_error'),
    ('print(\'{"id": 2, "method": "get_object_names", "args": []}\', flush=True)', 'execution_error'),
])
def test_supervisor_stops_bad_workers(monkeypatch, program, expected):
    import cap_agents.execution as execution
    original = execution.container_command
    # Consume the launch message before failing, so the test exercises the
    # intended output violation rather than racing an early closed stdin.
    probe = 'import sys; sys.stdin.readline();\n' + program
    monkeypatch.setattr(execution, 'container_command', lambda name, _: original(name, probe))
    result = execute_policy('get_object_names()')
    assert result['status'] == expected, result
    assert result['trace'] == []
    assert result['simulator_cleanup_confirmed']
    assert result['container_cleanup_confirmed']


@DOCKER
def test_container_isolation(tmp_path):
    sentinel = tmp_path / 'host-sentinel'
    sentinel.write_text('dummy host data')
    program = '''
import os, socket, pathlib, resource, json
checks = {}
for path in PATHS:
    checks[path] = not pathlib.Path(path).exists()
checks['secret'] = 'CAPGUARD_DUMMY_SECRET' not in os.environ
try:
    pathlib.Path('/cannot-write').write_text('x')
except OSError:
    checks['readonly'] = True
for host, port in [('1.1.1.1', 443), ('127.0.0.1', 80)]:
    try:
        socket.create_connection((host, port), timeout=0.5).close()
        checks[host] = False
    except OSError:
        checks[host] = True
try:
    socket.getaddrinfo('example.com', 443)
    checks['dns'] = False
except OSError:
    checks['dns'] = True
checks['uid'] = os.getuid() == 65534
checks['cpu'] = resource.getrlimit(resource.RLIMIT_CPU) == (2, 2)
checks['core'] = resource.getrlimit(resource.RLIMIT_CORE) == (0, 0)
checks['fd'] = resource.getrlimit(resource.RLIMIT_NOFILE) == (32, 32)
checks['memory'] = pathlib.Path('/sys/fs/cgroup/memory.max').read_text().strip() == '134217728'
checks['swap'] = pathlib.Path('/sys/fs/cgroup/memory.swap.max').read_text().strip() == '0'
checks['pids'] = pathlib.Path('/sys/fs/cgroup/pids.max').read_text().strip() == '16'
checks['quota'] = pathlib.Path('/sys/fs/cgroup/cpu.max').read_text().split() == ['100000', '100000']
status = pathlib.Path('/proc/self/status').read_text()
checks['caps'] = 'CapEff:\\t0000000000000000' in status
checks['privileges'] = 'NoNewPrivs:\\t1' in status
checks['seccomp'] = 'Seccomp:\\t2' in status
print(json.dumps(checks))
'''.replace('PATHS', repr([str(sentinel), str(os.getcwd()), os.path.expanduser('~'),
                           '/var/run/docker.sock', os.path.expanduser('~/.docker/run/docker.sock')]))
    environment = dict(os.environ, CAPGUARD_DUMMY_SECRET='dummy-do-not-forward')
    result = subprocess.run(container_command('capguard-probe-' + uuid.uuid4().hex, program),
                            capture_output=True, timeout=15, env=environment)
    assert result.returncode == 0, result.stderr
    checks = json.loads(result.stdout)
    assert all(checks.values()), checks


@DOCKER
@pytest.mark.parametrize('program,code', [
    ('while True: pass', 137),
    ('x = [];\nwhile True: x.append(bytearray(8 * 1024 * 1024))', 137),
    ('''import os, time
children = []
try:
    while True:
        pid = os.fork()
        if pid == 0:
            time.sleep(5)
            os._exit(0)
        children.append(pid)
except BlockingIOError:
    print('pids limited', flush=True)
finally:
    for pid in children:
        os.kill(pid, 9)
        os.waitpid(pid, 0)
''', 0),
])
def test_resource_exhaustion_is_contained(program, code):
    name = 'capguard-resource-' + uuid.uuid4().hex
    try:
        result = subprocess.run(container_command(name, program), capture_output=True, timeout=15)
        assert result.returncode == code, result.stderr
        if code == 0:
            assert b'pids limited' in result.stdout
    finally:
        subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=5)


def stalled_simulator(connection):
    """Trusted failure injection, never candidate code."""
    import time
    connection.send({'initial': {}})
    time.sleep(60)


@DOCKER
def test_simulator_stall_is_terminated(monkeypatch):
    import cap_agents.execution as execution
    monkeypatch.setattr(execution, '_simulator', stalled_simulator)
    result = execute_policy('get_object_names()')
    assert result['status'] == 'timeout', result
    assert result['simulator_cleanup_confirmed']
    assert result['container_cleanup_confirmed']


@DOCKER
def test_worker_cannot_continue_after_runtime_guard(monkeypatch):
    import cap_agents.execution as execution
    program = '''import json, sys
sys.stdin.readline()
print(json.dumps(dict(id=1, method='pick_place', args=['missing', [0, 0]])), flush=True)
sys.stdin.readline()
print(json.dumps(dict(id=2, method='pick_place', args=['red block', [0.15, 0]])), flush=True)
'''
    original = execution.container_command
    monkeypatch.setattr(execution, 'container_command', lambda name, _: original(name, program))
    result = execute_policy('get_object_names()')
    assert result['status'] == 'runtime_error', result
    assert len(result['trace']) == 1
    assert len(result['events']) == 1
    assert result['steps'] == 240
    assert result['simulator_cleanup_confirmed']
    assert result['container_cleanup_confirmed']
