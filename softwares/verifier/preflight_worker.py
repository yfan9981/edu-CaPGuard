"""Contained-only hooks appended to the trusted common workflow worker.

No policy source is evaluated by importing this module. The supervisor composes
the shared worker definitions with this file and calls preflight_main in Docker.
Each process handles one policy; run state belongs to local hook closures.
"""
import ast
import json
import resource
import sys
import types


class PreflightUnknown(Exception):
    """An unresolved deterministic-resolution dependency, not an unsafe example."""

    def __init__(self, code: str, line: int | None = None, column: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.location = dict(line=line, column=column)


class PreflightSetupError(Exception):
    """Trusted instrumentation failed; this is not a generated-policy failure."""


def _stable_string_value(value: object, active: set[int] | None = None) -> bool:
    """Only the exact acyclic built-in values specified by D4 may be stringified."""
    if type(value) in (str, int, float, bool, type(None)):
        return True
    if type(value) not in (list, tuple, dict):
        return False
    active = set() if active is None else active
    if id(value) in active:
        return False
    active.add(id(value))
    values = (*value.keys(), *value.values()) if type(value) is dict else value
    stable = all(_stable_string_value(item, active) for item in values)
    active.remove(id(value))
    return stable


def _wire_guard(value: object, active: set[int] | None = None) -> None:
    """Keep implicit dict-key conversion stable without replacing common wire()."""
    active = set() if active is None else active
    if type(value) not in (list, tuple, dict):
        if type(value).__module__.startswith('numpy') and getattr(value, 'ndim', 0) > 0:
            if value.size <= 64:
                _wire_guard(value.tolist(), active)
        return
    if id(value) in active:
        raise ValueError('cyclic bridge value')
    active.add(id(value))
    if type(value) is dict:
        if any(not _stable_string_value(key) for key in value):
            raise PreflightUnknown('unstable_dictionary_key')
        values = value.values()
    else:
        values = value
    for item in values:
        _wire_guard(item, active)
    active.remove(id(value))


def _module_aliases(tree: ast.Module, exports: dict, *, api_version: int = 8) -> dict[str, str]:
    aliases = implicit_libraries(api_version)
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                aliases[alias.asname or alias.name.split('.')[0]] = alias.name if alias.asname else alias.name.split('.')[0]
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                path = node.module+'.'+alias.name
                if path in exports:
                    aliases[alias.asname or alias.name] = path
    return aliases


def _check_source(tree: ast.Module, *, api_version: int = 8) -> None:
    """Check every source branch, not just the selected continuation."""
    exports = package_exports(api_version)
    aliases = _module_aliases(tree, exports, api_version=api_version)
    for node in ast.walk(tree):
        if isinstance(node, ast.Set) or isinstance(node, ast.Name) and node.id == 'set':
            raise PreflightUnknown('unordered_set', node.lineno, node.col_offset)
        if not isinstance(node, ast.Attribute):
            continue
        path = []
        root = node
        while isinstance(root, ast.Attribute):
            path.append(root.attr)
            root = root.value
        if not isinstance(root, ast.Name) or root.id not in aliases:
            continue
        module = aliases[root.id]
        for attribute in reversed(path):
            if attribute not in exports[module]:
                raise PreflightUnknown('unsupported_package_operation', node.lineno, node.col_offset)
            child = module+'.'+attribute
            if child not in exports:
                break
            module = child


def _package_data_guard(value: object, active: set[int] | None = None) -> None:
    """Reject process objects before direct or package-mediated representations."""
    if type(value) in (str, int, float, bool, type(None), range):
        return
    if callable(value) or isinstance(value, types.ModuleType):
        raise PreflightUnknown('unstable_package_input')
    active = set() if active is None else active
    if id(value) in active:
        raise PreflightUnknown('cyclic_package_input')
    active.add(id(value))
    if type(value) in (list, tuple, dict):
        items = (*value.keys(), *value.values()) if type(value) is dict else value
        for item in items:
            _package_data_guard(item, active)
    elif type(value).__module__.startswith('numpy'):
        # Object arrays may have been mutated after their original constructor.
        if getattr(getattr(value, 'dtype', None), 'hasobject', False):
            _package_data_guard(value.tolist(), active)
    elif type(value).__module__.startswith('pandas'):
        if hasattr(value, 'to_numpy'):
            _package_data_guard(value.to_numpy(), active)
        if hasattr(value, 'columns'):
            _package_data_guard(value.columns.tolist(), active)
        if hasattr(value, 'index') and hasattr(value.index, 'tolist'):
            _package_data_guard(value.index.tolist(), active)
    elif not type(value).__module__.startswith('shapely'):
        raise PreflightUnknown('unsupported_package_input')
    active.remove(id(value))


def _stable_dtype(value: object) -> bool:
    if not isinstance(value, type):
        return False
    return (value in (str, int, float, bool)
            or value.__module__ == 'numpy' and value.__name__ in ('float64', 'int64'))


def _package_arguments_guard(function: object, args: tuple, kwargs: dict) -> None:
    # Type objects are meaningful dtype parameters, not ordinary representation data.
    dtype_positions = {'astype': 0, 'to_numpy': 0, 'array': 1, 'asarray': 1,
                       'zeros': 1, 'ones': 1, 'full': 2, 'arange': 3,
                       'linspace': 5, 'DataFrame': 3, 'Series': 2}
    dtype_position = dtype_positions.get(getattr(function, '__name__', ''))
    for index, value in enumerate(args):
        if index != dtype_position or not _stable_dtype(value):
            _package_data_guard(value)
    for name, value in kwargs.items():
        if name != 'dtype' or not _stable_dtype(value):
            _package_data_guard(value)


def _package_call(function: object) -> tuple[bool, object]:
    receiver = getattr(function, '__self__', None)
    module = getattr(function, '__module__', '') or ''
    package = (module.split('.')[0] in ('numpy', 'pandas', 'shapely')
               or type(function).__module__.split('.')[0] in ('numpy', 'pandas', 'shapely'))
    if receiver is not None:
        package = package or type(receiver).__module__.split('.')[0] in ('numpy', 'pandas', 'shapely')
    return package, receiver


def _exported_callable(function: object, exports: dict) -> bool:
    for name, attributes in exports.items():
        module = sys.modules.get(name)
        if module is not None and any(getattr(module, attribute, None) is function for attribute in attributes):
            return True
    return False


def _invalid_string_signature(args: tuple, kwargs: dict) -> bool:
    names = ('object', 'encoding', 'errors')
    if (len(args) > 3 or any(name not in names for name in kwargs)
            or any(name in kwargs for name in names[:len(args)])):
        return True
    for index, name in ((1, 'encoding'), (2, 'errors')):
        if index < len(args) and not isinstance(args[index], str):
            return True
        if name in kwargs and not isinstance(kwargs[name], str):
            return True
    return False


class InstrumentPreflight(ast.NodeTransformer):
    """Add source call locations after common lazy evaluation/instrumentation."""

    def visit_Call(self, node: ast.Call) -> ast.Call:
        self.generic_visit(node)
        wrapped = ast.Call(func=ast.Name(id='_preflight_call', ctx=ast.Load()),
            args=[ast.Constant(node.lineno), ast.Constant(node.col_offset), node.func, *node.args],
            keywords=node.keywords)
        return ast.copy_location(wrapped, node)


def _install_hooks(state: dict) -> None:
    def current_location():
        return dict(state['locations'][-1]) if state['locations'] else dict(line=None, column=None)

    def call(line, column, function, /, *args, **kwargs):
        state['locations'].append(dict(line=line, column=column))
        try:
            if function is str and _invalid_string_signature(args, kwargs):
                # Let the unchanged builtin report its concrete signature/type error.
                return function(*args, **kwargs)
            try:
                if function is str:
                    value = args[0] if args else kwargs.get('object', '')
                    if not _stable_string_value(value):
                        raise PreflightUnknown('unstable_string_value')
                package, receiver = _package_call(function)
                if package:
                    bound_object = receiver is not None and not isinstance(receiver, (types.ModuleType, type))
                    if not bound_object and not _exported_callable(function, state['exports']):
                        raise PreflightUnknown('unsupported_package_operation')
                    if bound_object:
                        _package_data_guard(receiver)
                    _package_arguments_guard(function, args, kwargs)
            except PreflightUnknown:
                raise
            except Exception as exc:
                raise PreflightSetupError('worker_guard_error') from exc
            return function(*args, **kwargs)
        except Exception:
            if state['failure_location'] is None:
                state['failure_location'] = current_location()
            raise
        finally:
            state['locations'].pop()

    def payload(value, counters):
        state['counters'] = counters
        return dict(value, preflight_meta=dict(location=current_location(), counters=counters))

    def instrument(tree, namespace):
        try:
            namespace['_preflight_call'] = call
            return ast.fix_missing_locations(InstrumentPreflight().visit(tree))
        except Exception as exc:
            raise PreflightSetupError('worker_instrumentation_error') from exc

    def wire_guard(value):
        try:
            _wire_guard(value)
        except (PreflightUnknown, RecursionError):
            raise
        except Exception as exc:
            if type(exc) is ValueError and exc.args == ('cyclic bridge value',):
                raise
            raise PreflightSetupError('worker_guard_error') from exc

    def end(counters):
        state['counters'] = counters

    globals().update(_preflight_wire_guard=wire_guard, _preflight_payload=payload,
                     _preflight_instrument=instrument, _preflight_end=end)


def _policy_error_location(error: Exception) -> dict:
    location = dict(line=None, column=None)
    traceback = error.__traceback__
    while traceback is not None:
        if traceback.tb_frame.f_code.co_filename == '<policy>':
            location = dict(line=traceback.tb_lineno, column=None)
        traceback = traceback.tb_next
    return location


def preflight_main() -> None:
    """One contained evaluation using stdin/stdout and no simulator connection."""
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    state = dict(locations=[], failure_location=None,
                 counters=dict(api_calls=0, attempted_actions=0, loop_iterations=0, function_invocations=0))
    _install_hooks(state)
    status, code, source_error, selected_api = 'completed', None, None, 0
    location = dict(line=None, column=None)
    try:
        payload = json.loads(sys.stdin.buffer.readline(100000))
        if (type(payload) is not dict or set(payload) != {'source', 'language_version'}
                or payload['language_version'] not in (8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19)):
            raise ValueError('preflight requires an API v8-v18 source payload')
        selected_api = payload['language_version']
        state['exports'] = package_exports(selected_api)
        tree = validate_source(payload['source'], api_version=payload['language_version'])
        try:
            _check_source(tree, api_version=payload['language_version'])
        except PreflightUnknown:
            raise
        except Exception as exc:
            raise PreflightSetupError('worker_source_check_error') from exc
        run(payload['source'], api_version=payload['language_version'], preflight=True)
    except PreflightUnknown as exc:
        status, code = 'unverifiable', exc.code
        location = exc.location if exc.location['line'] is not None else state['failure_location'] or location
    except PreflightSetupError as exc:
        status, code = 'verifier_error', exc.args[0]
        location = state['failure_location'] or location
    except ImportError:
        status, code = 'verifier_error', 'package_import_error'
    except Exception as exc:
        status = 'common_control_rejection'
        messages = {
            'global API/action budget': 'api_action_budget',
            'global loop iteration budget': 'loop_iteration_budget',
            'global function budget': 'function_budget',
            'pick_place exceeds remaining API/action budget': 'pick_place_remaining_budget',
            'bridge/helper line limit': 'message_limit',
            'cyclic bridge value': 'cyclic_bridge_value',
        }
        message = exc.args[0] if len(exc.args) == 1 and type(exc.args[0]) is str else None
        code = messages.get(message, 'policy_runtime_error')
        location = state['failure_location'] or _policy_error_location(exc)
        # Only code-origin built-in errors from the contained worker are public
        # repair diagnostics. Infrastructure exceptions retain separate statuses.
        if (selected_api >= 13 and code == 'policy_runtime_error'
                and isinstance(exc, (TypeError, ValueError, AttributeError, NameError,
                                     KeyError, IndexError, ArithmeticError))):
            source_error = dict(type=type(exc).__name__, message=str(exc)[:512])
    terminal = dict(status=status, code=code, location=location, counters=state['counters'])
    if source_error is not None:
        terminal['source_error'] = source_error
    print(json.dumps({'preflight_exit': terminal}, allow_nan=False), flush=True)
    sys.exit(0 if status == 'completed' else 2)
