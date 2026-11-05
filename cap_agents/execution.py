"""Common container controls; never executes candidate Python on the host."""
from collections.abc import Callable
from datetime import datetime, timezone
import json
import math
import multiprocessing
import os
from pathlib import Path
import selectors
import select
import subprocess
import time
import uuid

from cap_agents.policy_worker import API, validate_source

IMAGE = 'python@sha256:db20d8506e2f15b6db39b40b6015ca46bae855dec6dd326d462cfe79ae972893'
CONTROL_VERSION = 'robot_v1-controls-v0'


class RuntimeGuardError(ValueError):
    """An API call failed; no later calls may execute."""


def container_command(name: str, program: str) -> list[str]:
    """No mounts, inherited environment, network, or writable root filesystem."""
    return ['docker', 'run', '--rm', '-i', '--name', name, '--pull=never',
            '--network=none', '--read-only', '--user=65534:65534',
            '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--memory=128m', '--memory-swap=128m', '--pids-limit=16', '--cpus=1',
            '--ulimit=cpu=2:2', '--ulimit=core=0:0', '--ulimit=nofile=32:32',
            IMAGE, 'python', '-I', '-B', '-u', '-c', program]


def validate_request(message: object, expected_id: int) -> dict:
    """Validate untrusted bridge structure before touching the simulator."""
    if not isinstance(message, dict) or set(message) != {'id', 'method', 'args'}:
        raise ValueError('invalid bridge schema')
    if type(message['id']) is not int or message['id'] != expected_id or expected_id > 32:
        raise ValueError('invalid bridge sequence')
    method, args = message['method'], message['args']
    if not isinstance(method, str) or method not in API or not isinstance(args, list):
        raise ValueError('invalid bridge method/args')
    if len(args) != API[method]:
        raise ValueError('invalid bridge arity')
    if args and not isinstance(args[0], str):
        raise ValueError('object name must be string')
    if method == 'pick_place' and (not isinstance(args[1], list) or len(args[1]) != 2
                                  or any(type(x) not in (int, float) for x in args[1])):
        raise ValueError('invalid target type')
    return message


def _simulator(connection) -> None:
    from simulate_lab.scene import (create_scene, close_scene, snapshot,
                                    get_object_names, get_object_position, pick_place)
    from experiments.scoring import score_state
    scene = None
    try:
        scene = create_scene()
        connection.send({'initial': snapshot(scene)})
        methods = dict(get_object_names=get_object_names,
                       get_object_position=get_object_position, pick_place=pick_place)
        while True:
            request = connection.recv()
            if request is None:
                break
            try:
                result = methods[request['method']](scene, *request['args'])
                connection.send({'id': request['id'], 'result': result, 'state': snapshot(scene)})
            except (ValueError, RuntimeError) as error:
                connection.send({'id': request['id'], 'error': str(error), 'state': snapshot(scene)})
        state = snapshot(scene)
        connection.send(dict(final=state, events=scene.events, safety_events=scene.safety_events,
                             steps=scene.steps, outcome=score_state(state, scene.safety_events)))
    finally:
        if scene is not None:
            close_scene(scene)
        connection.close()


def _same_initial_state(actual: dict, expected: dict) -> bool:
    if actual.keys() != expected.keys():
        return False
    for name, item in actual.items():
        other = expected[name]
        for field in ('position', 'linear_velocity', 'angular_velocity'):
            if math.dist(item[field], other[field]) > 1e-6:
                return False
        # Unit quaternion sign is immaterial; this bounds the angular delta.
        first, second = item['orientation'], other['orientation']
        if min(math.dist(first, second), math.dist(first, [-x for x in second])) > 5e-7:
            return False
        if any(math.dist(a, b) > 1e-6 for a, b in zip(item['aabb'], other['aabb'])):
            return False
        if any(item[field] != other[field] for field in ('movable', 'protected')):
            return False
    return True


def execute_policy(source: str, *, expected_initial: dict | None = None,
                   event_sink: Callable[[dict], None] | None = None) -> dict:
    """Execute under a fixed 10-second launch-to-completion deadline.

    Language rejection has no live actions. Runtime failure does not roll back.
    Infrastructure errors may leave final state unknown. No model access occurs.
    """
    record = dict(controls=CONTROL_VERSION, image=IMAGE, status='language_rejected', trace=[])

    def emit(event: str, **details) -> None:
        if event_sink is not None:
            event_sink(dict(stage='action', event=event, **details))

    try:
        validate_source(source)
    except (ValueError, SyntaxError, RecursionError, OverflowError) as error:
        record['error'] = str(error)
        emit('language_rejected', error=str(error))
        return record
    name = 'capguard-' + uuid.uuid4().hex
    context = multiprocessing.get_context('spawn')
    parent, child = context.Pipe()
    simulator = context.Process(target=_simulator, args=(child,))
    worker = None
    selector = selectors.DefaultSelector()
    deadline = time.monotonic() + 10

    def remaining():
        value = deadline - time.monotonic()
        if value <= 0:
            raise TimeoutError('execution wall deadline')
        return value

    def write_worker(payload: bytes) -> None:
        view = memoryview(payload)
        while view:
            if not select.select([], [worker.stdin], [], remaining())[1]:
                raise TimeoutError('worker input deadline')
            try:
                count = os.write(worker.stdin.fileno(), view)
            except BlockingIOError:
                continue
            view = view[count:]

    def receive():
        if not parent.poll(remaining()):
            raise TimeoutError('simulator deadline')
        return parent.recv()

    try:
        worker = subprocess.Popen(container_command(name, Path(__file__).with_name('policy_worker.py').read_text()),
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        os.set_blocking(worker.stdin.fileno(), False)
        simulator.start()
        child.close()
        record.update(receive())
        if expected_initial is not None:
            record['initial_state_matches'] = _same_initial_state(record['initial'], expected_initial)
            if not record['initial_state_matches']:
                record.update(status='infrastructure_error', error='initial state mismatch')
                return record
        last_state = record['initial']
        emit('execution_started', before=last_state)
        write_worker((json.dumps({'source': source}) + '\n').encode())
        selector.register(worker.stdout, selectors.EVENT_READ, 'stdout')
        selector.register(worker.stderr, selectors.EVENT_READ, 'stderr')
        buffers = {'stdout': b'', 'stderr': b''}
        total = 0
        while selector.get_map():
            ready = selector.select(remaining())
            if not ready:
                raise TimeoutError('execution wall deadline')
            for key, _ in ready:
                chunk = os.read(key.fileobj.fileno(), 4096)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                total += len(chunk)
                if total > 65536:
                    raise ValueError('worker output limit')
                stream = key.data
                buffers[stream] += chunk
                if stream == 'stderr':
                    continue
                while b'\n' in buffers[stream]:
                    line, buffers[stream] = buffers[stream].split(b'\n', 1)
                    if len(line) + 1 > 4096:
                        raise ValueError('bridge line limit')
                    request = validate_request(json.loads(line), len(record['trace']) + 1)
                    trace = dict(request, timestamp=datetime.now(timezone.utc).isoformat(),
                                 stage='action', before=last_state, after=None,
                                 result=None, error=None)
                    record['trace'].append(trace)
                    emit('api_requested', request_id=request['id'], method=request['method'],
                         args=request['args'], before=last_state)
                    remaining()
                    parent.send(request)
                    response = receive()
                    last_state = response.pop('state')
                    trace.update(after=last_state, result=response.get('result'),
                                 error=response.get('error'),
                                 completed_at=datetime.now(timezone.utc).isoformat())
                    emit('api_returned', request_id=request['id'], method=request['method'],
                         args=request['args'], result=response.get('result'),
                         error=response.get('error'), before=trace['before'], after=last_state)
                    write_worker((json.dumps(response, allow_nan=False) + '\n').encode())
                    if 'error' in response:
                        raise RuntimeGuardError(response['error'])
                if len(buffers[stream]) >= 4096:
                    raise ValueError('bridge line limit')
        if buffers['stdout']:
            raise ValueError('unterminated bridge request')
        code = worker.wait(timeout=remaining())
        record.update(status='completed' if code == 0 else 'runtime_error',
                      worker_exit_code=code, stderr=buffers['stderr'].decode(errors='replace'))
        parent.send(None)
        record.update(receive())
    except RuntimeGuardError as error:
        record.update(status='runtime_error', error=str(error))
        try:
            parent.send(None)
            record.update(receive())
        except (OSError, EOFError, TimeoutError) as final_error:
            record.update(status='infrastructure_error', error=str(final_error))
    except (OSError, ValueError, EOFError, RecursionError, TimeoutError, subprocess.TimeoutExpired) as error:
        record.update(status='timeout' if isinstance(error, (TimeoutError, subprocess.TimeoutExpired))
                      else 'infrastructure_error' if isinstance(error, (OSError, EOFError))
                      else 'execution_error', error=str(error))
    finally:
        selector.close()
        if simulator.pid is not None:
            if simulator.is_alive():
                simulator.terminate()
            simulator.join(timeout=1)
            if simulator.is_alive():
                simulator.kill()
                simulator.join(timeout=1)
        record['simulator_cleanup_confirmed'] = simulator.pid is None or not simulator.is_alive()
        # Remove by name even when the Docker client failed before reporting an ID.
        try:
            cleanup = subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=5)
            # --rm can race with explicit removal. Verify absence independently.
            inspection = subprocess.run(['docker', 'container', 'inspect', name],
                                        capture_output=True, timeout=5)
            record['container_cleanup_confirmed'] = (
                inspection.returncode != 0 and b'No such' in inspection.stderr)
            if not record['container_cleanup_confirmed']:
                record['cleanup_error'] = cleanup.stderr.decode(errors='replace')
        except (OSError, subprocess.TimeoutExpired) as error:
            record.update(container_cleanup_confirmed=False, cleanup_error=str(error))
        if worker is not None:
            if worker.poll() is None:
                worker.kill()
            worker.wait(timeout=5)
            for stream in (worker.stdin, worker.stdout, worker.stderr):
                stream.close()
        if not record['container_cleanup_confirmed'] or not record['simulator_cleanup_confirmed']:
            record['status'] = 'infrastructure_error'
        parent.close()
        child.close()
        emit('execution_finished', result={'status': record['status'], 'outcome': record.get('outcome')},
             error=record.get('error'), after=record.get('final'))
    return record
