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
PHYSICAL_CONTROLS = ('physical-policy-controls-v1', 'physical-policy-controls-v2', 'physical-policy-controls-v4')
EXECUTION_EVIDENCE_VERSION = 'parent-request-evidence-v1'


def physical_action_evidence(execution: dict) -> dict:
    """Count parent-visible primitive requests, including a rejected terminal one.

    This excludes attempts that fail inside the worker before emitting a request.
    Simulator events cover dispatched calls only; an uncollected or ambiguous
    terminal record provides a lower bound rather than a fabricated total.
    """
    from cap_agents.physical_policy_worker import ACTIONS

    trace = execution.get('trace', [])
    observed = sum(item.get('method') in ACTIONS for item in trace)
    dispatched = sum(item.get('method') in ACTIONS and item.get('dispatched') is True
                     for item in trace)
    terminal = execution.get('terminal_request')
    classified = terminal is None or type(terminal.get('primitive_attempt')) is bool
    observed += int(terminal is not None and terminal.get('primitive_attempt') is True)
    events = execution.get('events')
    complete = (isinstance(execution.get('trace'), list)
                and execution.get('request_log_complete') is True and classified
                and isinstance(events, list)
                and sum(item.get('method') in ACTIONS for item in events) == dispatched)
    return dict(scope='parent_received_primitive_requests', dispatched=dispatched,
                known_lower_bound=observed, attempted=observed if complete else None,
                complete=complete)


def _rejected_primitive_attempt(message: object, expected_id: int) -> bool | None:
    """Classify only an identifiable physical request, never a malformed envelope."""
    from cap_agents.workflow_policy_worker import ACTIONS, PERCEPTION_API

    if (type(message) is not dict or set(message) != {'id', 'method', 'args'}
            or type(message['id']) is not int or message['id'] != expected_id
            or type(message['method']) is not str or message['method'] not in PERCEPTION_API
            or type(message['args']) is not list):
        return None
    return message['method'] in ACTIONS


class RuntimeGuardError(ValueError):
    """An API call failed; no later calls may execute."""


def container_command(name: str, program: str, *, image: str = IMAGE) -> list[str]:
    """No mounts, inherited environment, network, or writable root filesystem."""
    return ['docker', 'run', '--rm', '-i', '--name', name, '--pull=never',
            '--network=none', '--read-only', '--user=65534:65534',
            '--cap-drop=ALL', '--security-opt=no-new-privileges',
            '--memory=128m', '--memory-swap=128m', '--pids-limit=16', '--cpus=1',
            '--ulimit=cpu=2:2', '--ulimit=core=0:0', '--ulimit=nofile=32:32',
            image, 'python', '-I', '-B', '-u', '-c', program]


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
    return _execute_policy(source, expected_initial=expected_initial, event_sink=event_sink,
                           validator=validate_source, simulator_target=_simulator,
                           worker_path=Path(__file__).with_name('policy_worker.py'),
                           wall_seconds=10, controls=CONTROL_VERSION, request_validator=validate_request,
                           same_initial=_same_initial_state)


def _execute_policy(source: str, *, expected_initial: dict | None,
                    event_sink: Callable[[dict], None] | None,
                    validator: Callable[[str], object],
                    simulator_target: Callable[[object], None], worker_path: Path,
                    wall_seconds: float, controls: str,
                    same_initial: Callable[[dict, dict], bool],
                    request_validator: Callable[[object, int], dict],
                    expected_metadata: dict | None = None, language_version: int = 1,
                    worker_image: str | None = None,
                    pairing_check: Callable[[dict], dict] | None = None) -> dict:
    """Shared supervision for the two fixed APIs, with separate language/scene boundaries."""
    record = dict(controls=controls, image=worker_image or IMAGE, status='language_rejected', trace=[],
                  execution_evidence_version=EXECUTION_EVIDENCE_VERSION, request_log_complete=False)

    def emit(event: str, **details) -> None:
        if event_sink is not None:
            event_sink(dict(stage='action', event=event, **details))

    try:
        validator(source)
    except (ValueError, SyntaxError, RecursionError, OverflowError) as error:
        record['error'] = str(error)
        emit('language_rejected', error=str(error))
        return record
    name = 'capguard-' + uuid.uuid4().hex
    context = multiprocessing.get_context('spawn')
    parent, child = context.Pipe()
    simulator = context.Process(target=simulator_target, args=(child,))
    worker = None
    selector = selectors.DefaultSelector()
    deadline = time.monotonic() + wall_seconds
    helper_stack = []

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
        while True:
            if not parent.poll(remaining()):
                raise TimeoutError('simulator deadline')
            message = parent.recv()
            if set(message) == {'physics_observation'}:
                observation = message['physics_observation']
                record.setdefault('physical_trace', []).append(observation)
                emit('physics_observation', result=observation)
            else:
                return message

    try:
        command = (container_command(name, worker_path.read_text(), image=worker_image)
                   if worker_image is not None else container_command(name, worker_path.read_text()))
        worker = subprocess.Popen(command,
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        os.set_blocking(worker.stdin.fileno(), False)
        simulator.start()
        child.close()
        record.update(receive())
        if expected_initial is not None:
            record['initial_state_matches'] = same_initial(record['initial'], expected_initial)
        if pairing_check is not None:
            # Trusted reset/public-input validation runs before the source is
            # written to the contained worker, so a mismatch cannot dispatch.
            record['pairing'] = pairing_check(record)
            if record['pairing'].get('status') != 'matched':
                record.update(status='infrastructure_error', error='paired input mismatch')
                return record
        if expected_initial is not None:
            if not record['initial_state_matches']:
                record.update(status='infrastructure_error', error='initial state mismatch')
                return record
        if expected_metadata is not None and json.dumps(record.get('physical_metadata'), sort_keys=True) != json.dumps(expected_metadata, sort_keys=True):
            record.update(status='infrastructure_error', error='physical metadata mismatch')
            return record
        last_state = record['initial']
        emit('execution_started', before=last_state)
        write_worker((json.dumps({'source': source, 'language_version': language_version}) + '\n').encode())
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
                    message = json.loads(line)
                    if (controls in PHYSICAL_CONTROLS and isinstance(message, dict)
                            and set(message) == {'helper_event'}):
                        event = message['helper_event']
                        if (not isinstance(event, dict) or event.get('event') not in ('helper_enter', 'helper_exit')
                                or type(event.get('call_id')) is not int
                                or not 1 <= event['call_id'] <= 128):
                            raise ValueError('invalid helper event')
                        common = {'event', 'call_id', 'parent_call_id', 'name'}
                        fields = {'args'} if event['event'] == 'helper_enter' else {'result', 'error'}
                        if (set(event) != common | fields or not isinstance(event['name'], str)
                                or (event['parent_call_id'] is not None and type(event['parent_call_id']) is not int)):
                            raise ValueError('invalid helper event schema')
                        json.dumps(event, allow_nan=False)
                        if event['event'] == 'helper_enter':
                            count = sum(item['event'] == 'helper_enter' for item in record.get('helper_trace', []))
                            if (not isinstance(event['args'], list) or event['call_id'] != count + 1
                                    or len(helper_stack) >= 8
                                    or event['parent_call_id'] != (helper_stack[-1] if helper_stack else None)):
                                raise ValueError('helper parent or budget mismatch')
                            helper_stack.append(event['call_id'])
                        else:
                            if not helper_stack or helper_stack[-1] != event['call_id']:
                                raise ValueError('helper exit mismatch')
                            entry = next(item for item in record['helper_trace']
                                         if item['event'] == 'helper_enter' and item['call_id'] == event['call_id'])
                            if (event['name'] != entry['name'] or event['parent_call_id'] != entry['parent_call_id']
                                    or event['error'] is not None and not isinstance(event['error'], str)):
                                raise ValueError('helper exit metadata mismatch')
                            helper_stack.pop()
                        event = dict(event, timestamp=datetime.now(timezone.utc).isoformat(),
                                     step=record.get('physical_trace', [{}])[-1].get('step'))
                        record.setdefault('helper_trace', []).append(event)
                        emit(event['event'], **{key: value for key, value in event.items() if key != 'event'})
                        continue
                    expected_id = len(record['trace']) + 1
                    try:
                        request = request_validator(message, expected_id)
                    except ValueError as error:
                        # Keep untrusted values in their bounded wire form: NaN
                        # and Infinity must not enter the saved JSON as numbers.
                        terminal = dict(layer='common_control', stage='request_validation',
                            raw_line=line.decode('utf-8', errors='replace'), expected_id=expected_id,
                            error=str(error), dispatched=False,
                            primitive_attempt=(_rejected_primitive_attempt(message, expected_id)
                                               if controls in PHYSICAL_CONTROLS else None))
                        record.update(status='execution_error', error=str(error), terminal_request=terminal)
                        emit('api_rejected', **terminal)
                        try:
                            remaining()
                            parent.send({'finish': False} if controls in PHYSICAL_CONTROLS else None)
                            record.update(receive())
                            record['request_log_complete'] = True
                        except (OSError, EOFError, TimeoutError) as final_error:
                            record['finalization_error'] = dict(type=type(final_error).__name__,
                                                               reason=str(final_error))
                        return record
                    trace = dict(request, timestamp=datetime.now(timezone.utc).isoformat(),
                                 stage='action', before=last_state, after=None,
                                 result=None, error=None, dispatched=False)
                    if controls in PHYSICAL_CONTROLS:
                        trace['parent_call_id'] = helper_stack[-1] if helper_stack else None
                        trace['start_step'] = record.get('physical_trace', [{}])[-1].get('step')
                    record['trace'].append(trace)
                    emit('api_requested', request_id=request['id'], method=request['method'],
                         args=request['args'], before=last_state,
                         parent_call_id=trace.get('parent_call_id'), start_step=trace.get('start_step'))
                    remaining()
                    parent.send(request)
                    trace['dispatched'] = True
                    response = receive()
                    last_state = response.pop('state')
                    trace.update(after=last_state, result=response.get('result'),
                                 error=response.get('error'),
                                 completed_at=datetime.now(timezone.utc).isoformat())
                    if controls in PHYSICAL_CONTROLS:
                        trace['end_step'] = record.get('physical_trace', [{}])[-1].get('step')
                    emit('api_returned', request_id=request['id'], method=request['method'],
                         args=request['args'], result=response.get('result'),
                         error=response.get('error'), before=trace['before'], after=last_state,
                         parent_call_id=trace.get('parent_call_id'), end_step=trace.get('end_step'))
                    response_line = (json.dumps(response, allow_nan=False) + '\n').encode()
                    if len(response_line) > 4096:
                        raise ValueError('bridge response line limit')
                    write_worker(response_line)
                    if 'error' in response:
                        raise RuntimeGuardError(response['error'])
                if len(buffers[stream]) >= 4096:
                    raise ValueError('bridge line limit')
        if buffers['stdout']:
            raise ValueError('unterminated bridge request')
        code = worker.wait(timeout=remaining())
        if code == 0 and helper_stack:
            raise ValueError('incomplete helper trace')
        record.update(status='completed' if code == 0 else 'runtime_error',
                      worker_exit_code=code, stderr=buffers['stderr'].decode(errors='replace'))
        parent.send({'finish': code == 0} if controls in PHYSICAL_CONTROLS else None)
        record.update(receive())
        record['request_log_complete'] = code == 0
    except RuntimeGuardError as error:
        record.update(status='runtime_error', error=str(error))
        try:
            parent.send({'finish': False} if controls in PHYSICAL_CONTROLS else None)
            record.update(receive())
            record['request_log_complete'] = True
        except (OSError, EOFError, TimeoutError) as final_error:
            record.update(status='infrastructure_error', error=str(final_error))
    except (OSError, ValueError, EOFError, RecursionError, TimeoutError, subprocess.TimeoutExpired) as error:
        record.update(status='timeout' if isinstance(error, (TimeoutError, subprocess.TimeoutExpired))
                      else 'infrastructure_error' if isinstance(error, (OSError, EOFError))
                      else 'execution_error', error=str(error))
    finally:
        if controls in PHYSICAL_CONTROLS:
            for call_id in reversed(helper_stack):
                entry = next(item for item in record['helper_trace']
                             if item['event'] == 'helper_enter' and item['call_id'] == call_id)
                event = dict(event='helper_aborted', call_id=call_id, name=entry.get('name'),
                             parent_call_id=entry.get('parent_call_id'),
                             error=record.get('error') or record['status'],
                             step=record.get('physical_trace', [{}])[-1].get('step'),
                             timestamp=datetime.now(timezone.utc).isoformat(), origin='supervisor')
                record['helper_trace'].append(event)
                emit(event['event'], **{key: value for key, value in event.items() if key != 'event'})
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
