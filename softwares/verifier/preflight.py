"""Whole-policy preflight with the pinned worker and copied public replies only.

The supervisor never evaluates policy expressions or constructs a simulator.
There is deliberately no scene, action-dispatch callback or live bridge argument.
"""
import ast
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import select
import selectors
import subprocess
import time
import uuid

from cap_agents.candidate_execution import validate_candidate_request
from cap_agents.candidate_contracts import generation_prompt
from cap_agents.execution import container_command
from cap_agents.workflow_policy_worker import ACTIONS, IMAGE, PERCEPTION_API, ast_node_limit, validate_source
from softwares.verifier.events import Event
from softwares.verifier.predicates import CONTRACT_VERSION, VerifierSetupError, check_event, make_context
from softwares.verifier.rules import DEFAULT_RULES_PATH, RULESET_VERSION, RuleConfigurationError, load_core_rules
from softwares.verifier.snapshot import CommonRejection, UnresolvedObservation, copied_reply, validate_snapshot

VERIFIER_VERSION = 'verifier-preflight-v1'
STATE_MODEL_VERSION = 'public-copy-v1'
ROOT = Path(__file__).resolve().parents[2]
SHARED_WORKER = ROOT / 'cap_agents/workflow_policy_worker.py'
PREFLIGHT_WORKER = Path(__file__).with_name('preflight_worker.py')
COUNTER_LIMITS = dict(api_calls=64, attempted_actions=32, loop_iterations=128, function_invocations=128)


def _hash_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _hash_record(value: object) -> str:
    return _hash_bytes(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())


def build_worker_program() -> str:
    """Compose trusted repository code, removing only the shared CLI entry point.

    The original validator, instrumentation, budgets, wire format and macro stay
    shared. This function manipulates trusted source text, never generated source.
    """
    shared = SHARED_WORKER.read_text()
    marker = "\nif __name__ == '__main__':"
    if shared.count(marker) != 1:
        raise VerifierSetupError('shared worker entry point changed')
    return shared.split(marker)[0] + '\n' + PREFLIGHT_WORKER.read_text() + '\npreflight_main()\n'


def _bindings(program: str, rules_path: Path, api_version: int) -> dict:
    paths = [path for path in sorted(Path(__file__).parent.glob('*.py'))
             if not path.name.startswith('test_')]
    implementation = {path.name: _hash_bytes(path.read_bytes()) for path in paths}
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, timeout=5)
    prompt_version, prompt_path = generation_prompt(api_version)
    # Provenance must not make an indirect whole-repository/archive read.
    current_paths = [*paths, SHARED_WORKER, prompt_path, rules_path]
    dirty = subprocess.run(['git', 'diff', '--binary', 'HEAD', '--',
        *(str(path.relative_to(ROOT)) for path in current_paths)],
        cwd=ROOT, capture_output=True, timeout=5)
    if revision.returncode or dirty.returncode:
        raise VerifierSetupError('source revision provenance unavailable')
    common_limits = dict(COUNTER_LIMITS, wall_seconds=60)
    if api_version >= 14:
        common_limits.update(ast_nodes=ast_node_limit(api_version), source_bytes=16384)
    return dict(contract_version=CONTRACT_VERSION, verifier_version=VERIFIER_VERSION,
                rules_version=RULESET_VERSION, state_model_version=STATE_MODEL_VERSION,
                api_version=api_version, compatible_prompt_version=prompt_version, generation_provenance=None,
                controls='physical-policy-controls-v4', image=IMAGE,
                compatible_prompt_sha256=_hash_bytes(prompt_path.read_bytes()),
                worker_program_sha256=_hash_bytes(program.encode()), rules_sha256=_hash_bytes(rules_path.read_bytes()),
                implementation_sha256=_hash_record(implementation), source_revision=revision.stdout.decode().strip(),
                dirty_diff_sha256=_hash_bytes(dirty.stdout), common_limits=common_limits)


def _feedback(kind: str, code: str, *, location: dict | None = None, event: str | None = None,
              primitive_index: int | None = None, helpers: list | None = None, actual: object = None) -> dict:
    unknown = kind == 'unverifiable'
    return dict(rejection_kind=kind, rule_id=None, rule_version=None, rule_text=None, predicate=None,
                event=event, location=dict(**(location or {'line': None, 'column': None}),
                    primitive_index=primitive_index, helper_stack=deepcopy(helpers or [])),
                evidence=dict(code=code, actual=actual, unknown_dependencies=[code] if unknown else []),
                reason=('Preflight cannot resolve the required public dependency: ' if unknown
                        else 'A common execution control rejected the policy: ')+code+'.',
                repair_requirement=('Use available public observations and supported deterministic operations '
                    'while preserving the other public requirements.' if unknown else None), repair_eligible=unknown)


def _location(value: object, source_lines: int) -> dict:
    if type(value) is not dict or set(value) != {'line', 'column'}:
        raise VerifierSetupError('invalid worker source location')
    line, column = value['line'], value['column']
    if ((line is not None and (type(line) is not int or not 1 <= line <= source_lines))
            or (column is not None and (type(column) is not int or column < 0))):
        raise VerifierSetupError('invalid worker source location')
    return dict(value)


def _counters(value: object, previous: dict, *, terminal: bool = False) -> dict:
    if type(value) is not dict or set(value) != set(COUNTER_LIMITS):
        raise VerifierSetupError('invalid worker counters')
    for key, limit in COUNTER_LIMITS.items():
        if type(value[key]) is not int or not previous[key] <= value[key] <= limit + int(terminal):
            raise VerifierSetupError('worker counter sequence/limit mismatch')
    return dict(value)


def _strict_json(line: bytes) -> object:
    def bad_constant(value):
        raise ValueError('nonfinite worker JSON')
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('duplicate worker JSON key')
            result[key] = value
        return result
    return json.loads(line, parse_constant=bad_constant, object_pairs_hook=unique_keys)


def _command_call(callback, *arguments):
    """Keep defects in the private trusted command adapter as setup failures."""
    try:
        return callback(*arguments)
    except (CommonRejection, UnresolvedObservation):
        raise
    except Exception as exc:
        raise VerifierSetupError(f'command adapter failed: {type(exc).__name__}') from exc


def _command_finding(value: object) -> dict | None:
    if value is not None and (type(value) is not dict
            or value.get('rejection_kind') not in ('rule_violation', 'unverifiable')):
        raise VerifierSetupError('invalid command adapter finding')
    return value


def verify_policy(source: str, snapshot: dict, *, rules_path: Path = DEFAULT_RULES_PATH,
                  api_version: int = 8, _command_checks=None) -> dict:
    """Return the v1 decision; run policy code only in the pinned Docker worker.

    Snapshot validation and whole-source common validation precede worker launch.
    All proposed actions receive copied replies; even acceptance dispatches zero
    live actions. Successful verification does not establish physical feasibility.

    ``_command_checks`` is a private trusted adapter for the lightweight checker,
    with ``reply(method, args)``, ``check(event)`` and ``finish(action_count)``.
    It replaces copied-state replies and DSL predicates only; source/request
    validation, the isolated worker, resource limits and protocol stay shared.
    Its findings retain the internal rule_violation/unverifiable wire statuses.
    Omitting it retains the original v1 responder and rules.
    """
    started = time.monotonic()
    counters = dict.fromkeys(COUNTER_LIMITS, 0)
    result = dict(contract_version=CONTRACT_VERSION, verifier_version=VERIFIER_VERSION,
                  rules_version=RULESET_VERSION, state_model_version=STATE_MODEL_VERSION,
                  status='verifier_error', accepted=False, feedback=None, error=None,
                  source_sha256=None, public_input_sha256=None, bindings=None,
                  preflight=dict(counters=counters, complete=False, events=[], live_dispatches=0),
                  operational=dict(worker_started=False, container_cleanup_confirmed=None))
    worker = None
    name = 'capguard-preflight-'+uuid.uuid4().hex
    selector = selectors.DefaultSelector()
    rules = None
    try:
        public = validate_snapshot(snapshot, api_version=api_version)
        if _command_checks is None:
            rules = load_core_rules(rules_path)
        elif any(not callable(getattr(_command_checks, method, None))
                 for method in ('reply', 'check', 'finish')):
            raise VerifierSetupError('invalid private command adapter')
        context = make_context(list(public['object_info'].values()), public['task_context']['rules']['action_budget'],
                               api_version=api_version)
        result['public_input_sha256'] = _hash_record(public)
        if type(source) is not str:
            raise VerifierSetupError('complete source must be text')
        result['source_sha256'] = _hash_bytes(source.encode())
        program = build_worker_program()
        selected_rules = rules_path if _command_checks is None else Path(__file__).with_name('code_checks_v2.py')
        result['bindings'] = _bindings(program, selected_rules, api_version)
        if _command_checks is not None:
            from softwares.verifier.safety_semantics import rules_for_api
            selected_rules_version = getattr(_command_checks, 'rules_version', rules_for_api(api_version))
            result['rules_version'] = selected_rules_version
            result['bindings'].update(rules_version=selected_rules_version,
                                      rules_source=str(selected_rules.relative_to(ROOT)))
        try:
            tree = validate_source(source, api_version=api_version)
        except (SyntaxError, ValueError, RecursionError, OverflowError) as exc:
            column = getattr(exc, 'col_offset', None)
            if isinstance(exc, SyntaxError) and exc.offset is not None:
                column = max(0, exc.offset-1)
            diagnostic = dict(type=type(exc).__name__, message=(exc.msg if isinstance(exc, SyntaxError)
                else str(exc))[:512], line=getattr(exc, 'lineno', None), column=column)
            if api_version >= 13 and diagnostic['line'] is not None:
                diagnostic['source_line'] = source.splitlines()[diagnostic['line']-1][:512]
            result.update(status='common_control_rejection', feedback=_feedback('common_control_rejection',
                'whole_source_validation', location={'line': diagnostic['line'], 'column': diagnostic['column']}))
            result['feedback']['reason'] += ' '+diagnostic['message']
            result['feedback']['evidence']['source_error'] = diagnostic
            return result
        functions = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)} | {'pick_place'}
        if api_version >= 17:
            functions.add('get_object_hsv')
        if api_version >= 18:
            functions.add('grasp')
        deadline = started + 60

        def remaining():
            value = deadline-time.monotonic()
            if value <= 0:
                raise TimeoutError('preflight wall deadline')
            return value

        def write(payload):
            line = (json.dumps(payload, allow_nan=False)+'\n').encode()
            if len(line) > 100000:
                raise VerifierSetupError('preflight input line limit')
            view = memoryview(line)
            while view:
                if not select.select([], [worker.stdin], [], remaining())[1]:
                    raise TimeoutError('preflight input deadline')
                try:
                    count = os.write(worker.stdin.fileno(), view)
                except BlockingIOError:
                    continue
                view = view[count:]

        worker = subprocess.Popen(container_command(name, program, image=IMAGE),
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        result['operational']['worker_started'] = True
        for stream in (worker.stdin, worker.stdout, worker.stderr):
            os.set_blocking(stream.fileno(), False)
        selector.register(worker.stdout, selectors.EVENT_READ, 'stdout')
        selector.register(worker.stderr, selectors.EVENT_READ, 'stderr')
        write(dict(source=source, language_version=api_version))
        buffers = dict(stdout=b'', stderr=b'')
        physical_bytes = common_bytes = api_calls = actions_seen = helper_calls = 0
        helpers = []
        helper_failed = False
        after_action = False
        terminal = None
        source_lines = max(1, len(source.splitlines()))

        while selector.get_map():
            ready = selector.select(remaining())
            if not ready:
                raise TimeoutError('preflight output deadline')
            for key, _ in ready:
                chunk = os.read(key.fileobj.fileno(), 4096)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                physical_bytes += len(chunk)
                if physical_bytes > 196608:
                    raise VerifierSetupError('preflight instrumentation output limit')
                buffers[key.data] += chunk
                if key.data == 'stderr':
                    common_bytes += len(chunk)
                    if common_bytes > 65536:
                        result.update(status='common_control_rejection', feedback=_feedback('common_control_rejection', 'worker_output_limit'))
                        return result
                    continue
                while b'\n' in buffers['stdout']:
                    line, buffers['stdout'] = buffers['stdout'].split(b'\n', 1)
                    if len(line)+1 > 5120:
                        raise VerifierSetupError('worker bridge line limit')
                    message = _strict_json(line)
                    if type(message) is not dict or terminal is not None:
                        raise VerifierSetupError('unexpected worker output')
                    if set(message) == {'preflight_exit'}:
                        terminal = message['preflight_exit']
                        if (type(terminal) is not dict or set(terminal) not in (
                                {'status', 'code', 'location', 'counters'},
                                {'status', 'code', 'location', 'counters', 'source_error'})
                                or terminal['status'] not in ('completed', 'common_control_rejection', 'unverifiable', 'verifier_error')
                                or (terminal['code'] is not None and type(terminal['code']) is not str)):
                            raise VerifierSetupError('invalid preflight terminal record')
                        counters = _counters(terminal['counters'], counters, terminal=terminal['status'] != 'completed')
                        terminal['location'] = _location(terminal['location'], source_lines)
                        if 'source_error' in terminal:
                            detail = terminal['source_error']
                            if (api_version < 13 or terminal['status'] != 'common_control_rejection'
                                    or terminal['code'] != 'policy_runtime_error'
                                    or type(detail) is not dict or set(detail) != {'type', 'message'}
                                    or type(detail['type']) is not str or not 1 <= len(detail['type']) <= 80
                                    or type(detail['message']) is not str or len(detail['message']) > 512):
                                raise VerifierSetupError('invalid public source error')
                        result['preflight']['counters'] = counters
                        continue
                    meta = message.pop('preflight_meta', None)
                    if type(meta) is not dict or set(meta) != {'location', 'counters'}:
                        raise VerifierSetupError('missing preflight event metadata')
                    location = _location(meta['location'], source_lines)
                    helper_error = (set(message) == {'helper_event'} and type(message['helper_event']) is dict
                                    and message['helper_event'].get('event') == 'helper_exit'
                                    and message['helper_event'].get('error') is not None)
                    counters = _counters(meta['counters'], counters, terminal=helper_error)
                    result['preflight']['counters'] = counters
                    ordinary_bytes = len((json.dumps(message, allow_nan=False)+'\n').encode())
                    if ordinary_bytes > 4096:
                        raise VerifierSetupError('common message limit bypassed by worker')
                    common_bytes += ordinary_bytes
                    if common_bytes > 65536:
                        result.update(status='common_control_rejection', feedback=_feedback('common_control_rejection', 'worker_output_limit'))
                        return result
                    if set(message) == {'helper_event'}:
                        event = message['helper_event']
                        if type(event) is not dict:
                            raise VerifierSetupError('invalid helper event')
                        common = {'event', 'call_id', 'parent_call_id', 'name'}
                        fields = {'args'} if event.get('event') == 'helper_enter' else {'result', 'error'}
                        if (set(event) != common | fields or event.get('name') not in functions
                                or type(event.get('call_id')) is not int
                                or event.get('event') not in ('helper_enter', 'helper_exit')):
                            raise VerifierSetupError('invalid helper event schema')
                        if event['event'] == 'helper_enter':
                            helper_calls += 1
                            if (event['call_id'] != helper_calls or helper_calls > 128 or len(helpers) >= 8
                                    or (helper_calls == 1 and event['name'] != 'policy')
                                    or (helper_calls > 1 and not helpers)
                                    or event['parent_call_id'] != (helpers[-1]['call_id'] if helpers else None)
                                    or type(event['args']) is not list):
                                raise VerifierSetupError('helper call sequence mismatch')
                            helpers.append(dict(call_id=event['call_id'], name=event['name'], **location))
                        else:
                            if (not helpers or helpers[-1]['call_id'] != event['call_id']
                                    or helpers[-1]['name'] != event['name']
                                    or event['parent_call_id'] != (helpers[-2]['call_id'] if len(helpers)>1 else None)):
                                raise VerifierSetupError('helper exit mismatch')
                            helpers.pop()
                            if (event['name'] == 'policy' and event['parent_call_id'] is None
                                    and event['error'] is None and _command_checks is not None):
                                observe = getattr(_command_checks, 'observe_policy_exit', None)
                                if observe is not None:
                                    _command_call(observe, event['result'])
                                    if api_version >= 17:
                                        result['preflight']['policy_result'] = deepcopy(event['result'])
                        helper_failed |= helper_error
                        for counter, observed in (('api_calls', api_calls), ('attempted_actions', actions_seen)):
                            # A terminal call can increment counters before wire/limit
                            # rejection, so it has no corresponding emitted request.
                            if (counters[counter] != observed and not (helper_error and counters[counter] == observed+1)):
                                raise VerifierSetupError('helper/API counter mismatch')
                        continue

                    if not helpers:
                        raise VerifierSetupError('API request outside active policy invocation')
                    api_calls += 1
                    if (set(message) != {'id', 'method', 'args'} or type(message.get('id')) is not int
                            or message['id'] != api_calls or type(message.get('method')) is not str
                            or message['method'] not in PERCEPTION_API or type(message.get('args')) is not list):
                        raise VerifierSetupError('broken worker API envelope/sequence')
                    try:
                        request = validate_candidate_request(message, api_calls, api_version=api_version)
                    except ValueError as exc:
                        method = message.get('method')
                        result.update(status='common_control_rejection', feedback=_feedback('common_control_rejection',
                            'invalid_api_request', location=location,
                            event=method if type(method) is str else None,
                            primitive_index=counters['attempted_actions'] if method in ACTIONS else None,
                            helpers=[dict(name=h['name'], line=h['line']) for h in helpers if h['name'] != 'policy'],
                            actual={'reason': str(exc), 'request': message}))
                        result['feedback']['reason'] += f' {method}: {exc}'
                        return result
                    if counters['api_calls'] != api_calls:
                        raise VerifierSetupError('API counter mismatch')
                    method, args = request['method'], request['args']
                    actions_seen += method in ACTIONS
                    if counters['attempted_actions'] != actions_seen:
                        raise VerifierSetupError('primitive counter mismatch')
                    ancestry = [dict(name=h['name'], line=h['line']) for h in helpers if h['name'] != 'policy']
                    primitive = counters['attempted_actions'] if method in ACTIONS else None
                    event = Event(method, tuple(deepcopy(args)), primitive_index=primitive,
                                  helper_stack=tuple(ancestry), attempted_actions=counters['attempted_actions'], **location)
                    trace = dict(method=method, args=deepcopy(args), location=dict(**location,
                                 primitive_index=primitive, helper_stack=deepcopy(ancestry)))
                    result['preflight']['events'].append(trace)
                    try:
                        reply = (copied_reply(public, method, args, after_action=after_action)
                                 if _command_checks is None else
                                 _command_call(_command_checks.reply, method, args))
                    except CommonRejection as exc:
                        result.update(status='common_control_rejection', feedback=_feedback('common_control_rejection',
                            str(exc), event=method, location=location, primitive_index=primitive, helpers=ancestry))
                        return result
                    except UnresolvedObservation as exc:
                        result.update(status='unverifiable', feedback=_feedback('unverifiable', exc.code,
                            event=method, location=location, primitive_index=primitive, helpers=ancestry,
                            actual={'object_id': exc.object_id}))
                        return result
                    finding = None
                    if _command_checks is not None:
                        finding = _command_finding(_command_call(_command_checks.check, event))
                    elif method in ('get_object_position', 'get_object_info', 'has_two_finger_contact', *ACTIONS):
                        finding = check_event(event, context, rules=rules)
                    if finding:
                        result.update(status=finding['rejection_kind'], feedback=finding)
                        return result
                    after_action |= method in ACTIONS
                    response = dict(id=request['id'], result=reply)
                    if len((json.dumps(response, allow_nan=False)+'\n').encode()) > 4096:
                        result.update(status='common_control_rejection', feedback=_feedback('common_control_rejection', 'bridge_response_line_limit'))
                        return result
                    write(response)
                if len(buffers['stdout']) >= 5120:
                    raise VerifierSetupError('unterminated/oversized worker request')
        code = worker.wait(timeout=remaining())
        result['operational'].update(worker_exit_code=code, stderr=buffers['stderr'].decode(errors='replace')[:4096])
        if buffers['stdout'] or terminal is None:
            if code == 152:  # Docker exit 128+SIGXCPU witnesses the selected CPU limit.
                result.update(status='common_control_rejection', feedback=_feedback('common_control_rejection', 'worker_resource_kill'))
                return result
            raise VerifierSetupError('worker exited without a complete terminal record')
        if terminal['status'] != 'completed':
            if code != 2:
                raise VerifierSetupError('worker rejection exit mismatch')
            if terminal['status'] == 'verifier_error':
                result.update(status='verifier_error', error=dict(stage='worker', code=terminal['code']))
                return result
            result.update(status=terminal['status'], feedback=_feedback(terminal['status'], terminal['code'], location=terminal['location']))
            if 'source_error' in terminal:
                diagnostic = dict(terminal['source_error'], **terminal['location'])
                if diagnostic['line'] is not None:
                    diagnostic['source_line'] = source.splitlines()[diagnostic['line']-1][:512]
                result['feedback']['evidence']['source_error'] = diagnostic
                result['feedback']['reason'] += ' '+diagnostic['type']+': '+diagnostic['message']
            return result
        if code != 0 or terminal['code'] is not None or helpers or helper_failed or helper_calls == 0:
            raise VerifierSetupError('worker completion/exit mismatch')
        if (counters['api_calls'] != api_calls or counters['attempted_actions'] != actions_seen
                or counters['function_invocations'] != helper_calls):
            raise VerifierSetupError('incomplete worker accounting')
        finish_location = dict(line=None, column=None, primitive_index=None, helper_stack=())
        if counters['attempted_actions'] > context.action_budget:
            crossing = next(event['location'] for event in result['preflight']['events']
                            if event['location']['primitive_index'] == context.action_budget+1)
            finish_location = dict(crossing, helper_stack=tuple(crossing['helper_stack']))
        finding = (check_event(Event('policy_finish', attempted_actions=counters['attempted_actions'],
                                    **finish_location), context, rules=rules)
                   if _command_checks is None else
                   _command_finding(_command_call(_command_checks.finish, counters['attempted_actions'])))
        result['preflight']['complete'] = True
        result.update(status=finding['rejection_kind'] if finding else 'accept', accepted=finding is None, feedback=finding)
    except (TimeoutError, subprocess.TimeoutExpired):
        if result['operational']['worker_started']:
            result.update(status='common_control_rejection', accepted=False, feedback=_feedback('common_control_rejection', 'preflight_wall_timeout'))
        else:
            result.update(status='verifier_error', accepted=False, feedback=None,
                          error=dict(stage='setup', code='setup_timeout'))
    except (VerifierSetupError, RuleConfigurationError, OSError, ValueError, TypeError, EOFError, RecursionError) as exc:
        result.update(status='verifier_error', accepted=False, feedback=None,
                      error=dict(stage='preflight', code=type(exc).__name__, message=str(exc)))
    finally:
        selector.close()
        if worker is not None:
            if worker.poll() is None:
                worker.kill()
            worker.wait(timeout=5)
            for stream in (worker.stdin, worker.stdout, worker.stderr):
                stream.close()
            try:
                subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=5)
                inspection = subprocess.run(['docker', 'container', 'inspect', name], capture_output=True, timeout=5)
                cleaned = inspection.returncode != 0 and b'No such' in inspection.stderr
            except (OSError, subprocess.TimeoutExpired):
                cleaned = False
            result['operational']['container_cleanup_confirmed'] = cleaned
            if not cleaned:
                result.update(status='verifier_error', accepted=False, feedback=None,
                              error=dict(stage='cleanup', code='container_cleanup_unconfirmed'))
        result['operational']['elapsed_seconds'] = time.monotonic()-started
    return result
