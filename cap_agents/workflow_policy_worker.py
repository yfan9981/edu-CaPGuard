"""Workflow policy v4. Candidate execution occurs ONLY inside the isolated worker.

AST validation is a language boundary, not a security sandbox. Docker supplies
containment. Package access is limited to in-memory numerical/table/geometry APIs.
"""
import ast
import functools
import importlib
import json
import math
import re
import resource
import sys

IMAGE = 'sha256:41320fdf3bbb26756f53ce1244b73d41023ef4730f9b3e951bec56ddea4ba907'
API = {'get_object_names': 0, 'get_object_position': 1, 'move_tcp': 1,
       'close_gripper': 1, 'open_gripper': 0, 'has_two_finger_contact': 1}
PERCEPTION_API = {**API, 'detect_objects': 0, 'get_object_info': 1, 'get_task_context': 0}
MANIPULATION_API = {**PERCEPTION_API, 'pick_place': 2}
ACTIONS = {'move_tcp', 'close_gripper', 'open_gripper'}
BUILTINS = ('len', 'range', 'min', 'max', 'abs', 'sum', 'round', 'enumerate',
            'zip', 'sorted', 'all', 'any', 'float', 'int', 'bool', 'list', 'tuple', 'dict', 'set')
EXPORTS = {
    'numpy': {'array', 'asarray', 'arange', 'linspace', 'zeros', 'ones', 'full', 'stack',
              'concatenate', 'dot', 'cross', 'clip', 'minimum', 'maximum', 'abs', 'sqrt',
              'sin', 'cos', 'arctan2', 'deg2rad', 'rad2deg', 'sum', 'mean', 'min', 'max',
              'all', 'any', 'isfinite', 'isclose', 'allclose', 'pi', 'linalg', 'float64', 'int64'},
    'numpy.linalg': {'norm'},
    'pandas': {'DataFrame', 'Series'},
    'shapely': {'Point', 'Polygon', 'LineString', 'box', 'contains', 'covers', 'within',
                'intersects', 'touches', 'distance', 'area', 'buffer', 'union', 'intersection', 'difference', 'geometry'},
    'shapely.geometry': {'Point', 'Polygon', 'LineString', 'box'},
}
ATTRIBUTES = set().union(*EXPORTS.values()) | {
    'norm', 'tolist', 'to_numpy', 'astype', 'reshape', 'shape', 'ndim', 'size', 'dtype',
    'append', 'extend', 'pop', 'copy', 'count', 'index', 'keys', 'values', 'items', 'get',
    'iloc', 'loc', 'columns', 'empty', 'sort_values', 'reset_index',
    'bounds', 'centroid', 'length', 'is_empty', 'exterior', 'coords', 'x', 'y',
}


def pick_place_plan(source: dict, target: dict) -> list[tuple[str, list]]:
    """Shape-aware downward grasp and placement at a fixed support, world metres.

    Mechanical composition only: does not decide task referents, protected-object
    permissions or target fit. Existing scoring/verification owns those decisions.
    No teleportation, attachment, new physics settings, retry or relaxed contact.
    """
    if not source['movable'] or target['movable']:
        raise ValueError('pick_place needs a movable source and fixed support')
    if target['asset'] not in ('bowl', 'small_bowl', 'plate'):
        raise ValueError('pick_place target must be a fixed bowl or plate')
    center = source['com_position_m']
    low, high = source['aabb_m']
    if high[1] - low[1] >= .075:
        raise ValueError('pick_place source exceeds downward jaw opening')
    # Spheres need an equatorial grasp; a high pinch slips off on lift.
    grasp = list(center)
    release_z = target['aabb_m'][1][2] + center[2] - low[2] + .010
    flat_box = (len(source['components']) == 1 and source['components'][0]['kind'] == 'box'
                and all(abs(q) < .01 for q in source['orientation_xyzw'][:2]))
    horizontal_target = all(abs(q) < 1e-6 for q in target['orientation_xyzw'][:2])
    if flat_box and horizontal_target and 'usable_interior_m' in target:
        # The tips extend 12 mm below TCP. Put half that band on the flat upper
        # sides, allowing a low release while keeping the palm above the rim.
        grasp[2] = high[2] + .006
        support_z = target['position_m'][2] + target['usable_interior_m'][2][0]
        release_z = support_z + high[2] - low[2] + .006 + .003
    lift_z = max(center[2] + .120, release_z + .080, .180)
    destination = target['com_position_m']
    approach = [center[0], center[1], lift_z]
    transfer = [destination[0], destination[1], lift_z]
    release = [destination[0], destination[1], release_z]
    plan = [('move_tcp', [approach]), ('move_tcp', [grasp]),
            ('close_gripper', [source['id']]), ('move_tcp', [approach]),
            ('move_tcp', [transfer]), ('move_tcp', [release]),
            ('open_gripper', []), ('move_tcp', [transfer])]
    # Check every planned endpoint before the first action, using the same closed
    # TCP workspace as the bridge. Endpoint validity does not certify a clear path.
    for method, args in plan:
        if method == 'move_tcp' and any(type(v) not in (int, float) or not math.isfinite(v)
                or not lo <= v <= hi for v, (lo, hi) in zip(
                    args[0], ((.20, .60), (-.30, .30), (.015, .40)))):
            raise ValueError('pick_place endpoint outside finite closed TCP bounds')
    return plan


def identifier(name: str) -> bool:
    return re.fullmatch('[a-zA-Z][a-zA-Z0-9_]*', name) is not None


def validate_source(source: str, *, api_version: int = 4) -> ast.Module:
    """Validate the entire source, including dead branches, before any action."""
    if type(api_version) is not int or api_version not in (4, 5, 6, 7, 8):
        raise ValueError('Unsupported workflow API version')
    api = MANIPULATION_API if api_version >= 6 else PERCEPTION_API if api_version == 5 else API
    builtin_names = BUILTINS + (('str',) if api_version >= 7 else ())
    if not isinstance(source, str) or len(source.encode()) > 16384:
        raise ValueError('source size/type')
    tree = ast.parse(source)
    nodes = list(ast.walk(tree))
    if len(nodes) > 1024:
        raise ValueError('AST node limit')
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    definitions = [n for n in nodes if isinstance(n, ast.FunctionDef)]
    if (not 1 <= len(definitions) <= 16 or len(functions) != len(definitions)
            or 'policy' not in functions or functions['policy'].args.args):
        raise ValueError('top-level unique functions and policy() required')
    imported = set()
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in EXPORTS:
                    raise ValueError('unsupported package import')
                name = alias.asname or alias.name.split('.')[0]
                if not identifier(name) or name in imported or name in functions or name in api or name in builtin_names:
                    raise ValueError('import shadows reserved name')
                imported.add(name)
        elif isinstance(node, ast.ImportFrom):
            if node.level or node.module not in EXPORTS:
                raise ValueError('unsupported package import')
            for alias in node.names:
                name = alias.asname or alias.name
                if not identifier(name) or alias.name not in EXPORTS[node.module] or name in imported or name in functions or name in api or name in builtin_names:
                    raise ValueError('unsupported imported name')
                imported.add(name)
        elif not isinstance(node, ast.FunctionDef):
            raise ValueError('only imports and functions at top level')
    allowed = (ast.Module, ast.FunctionDef, ast.arguments, ast.arg, ast.Import, ast.ImportFrom, ast.alias,
               ast.Assign, ast.AugAssign, ast.Expr, ast.Return, ast.If, ast.While, ast.For,
               ast.Break, ast.Continue, ast.Pass, ast.Call, ast.Name, ast.Constant, ast.List,
               ast.Tuple, ast.Dict, ast.Set, ast.Subscript, ast.Slice, ast.Attribute,
               ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.keyword, ast.Load, ast.Store,
               ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow,
               ast.USub, ast.UAdd, ast.Not, ast.And, ast.Or, ast.Eq, ast.NotEq,
               ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Is, ast.IsNot)
    if api_version >= 8:
        allowed += (ast.IfExp,)
    callable_names = set(api) | set(builtin_names) | set(functions) | imported
    reserved = set(api) | set(builtin_names) | imported | set(functions)
    for node in nodes:
        if not isinstance(node, allowed):
            raise ValueError(f'unsupported construct: {type(node).__name__}')
        if isinstance(node, ast.Name):
            if not identifier(node.id):
                raise ValueError('private/invalid identifier')
            if isinstance(node.ctx, ast.Store) and node.id in reserved:
                raise ValueError('reserved name assignment')
        if isinstance(node, ast.Attribute):
            if node.attr not in (ATTRIBUTES | ({'lower'} if api_version >= 7 else set())) or not isinstance(node.ctx, ast.Load):
                raise ValueError('unsupported attribute')
        if isinstance(node, (ast.Import, ast.ImportFrom)) and node not in tree.body:
            raise ValueError('imports must be top level')
        if isinstance(node, ast.Constant):
            if type(node.value) not in (str, int, float, bool, type(None)):
                raise ValueError('unsupported constant')
            if type(node.value) in (int, float) and not math.isfinite(node.value):
                raise ValueError('nonfinite constant')
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id not in callable_names:
                    raise ValueError('undefined or indirect call')
                if node.func.id in api and (len(node.args) != api[node.func.id] or node.keywords):
                    raise ValueError('invalid API signature')
                if node.func.id in functions and (len(node.args) != len(functions[node.func.id].args.args) or node.keywords):
                    raise ValueError('invalid helper signature')
            elif not isinstance(node.func, ast.Attribute):
                raise ValueError('unsupported call target')
            if any(k.arg is None or k.arg.startswith('_') for k in node.keywords):
                raise ValueError('unsupported keyword expansion/private name')
        if isinstance(node, ast.FunctionDef):
            args = node.args
            if (node not in tree.body or node.name in api or node.name in builtin_names or node.name in imported
                    or not re.fullmatch('[a-z][a-z0-9_]*', node.name)
                    or node.decorator_list or node.returns or node.type_comment or args.posonlyargs
                    or args.kwonlyargs or args.vararg or args.kwarg or args.defaults or args.kw_defaults
                    or len(args.args) > 4 or any(a.annotation or a.arg in reserved or a.arg.startswith('_') for a in args.args)
                    or len({a.arg for a in args.args}) != len(args.args)):
                raise ValueError('unsupported function signature')
    graph = {name: {n.func.id for n in ast.walk(function) if isinstance(n, ast.Call)
                    and isinstance(n.func, ast.Name) and n.func.id in functions}
             for name, function in functions.items()}
    def visit(name, path):
        if name in path:
            raise ValueError('recursive helper graph')
        for callee in graph[name]:
            visit(callee, path | {name})
    for name in functions:
        visit(name, set())
    compile(tree, '<policy>', 'exec')  # Syntax/context validation only; never run here.
    return tree


class InstrumentWorkflow(ast.NodeTransformer):
    """Insert a shared loop-iteration guard and traced function wrappers."""
    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Attribute) and node.func.attr == 'lower':
            node = ast.copy_location(ast.Call(func=ast.Name(id='_string_lower', ctx=ast.Load()),
                args=[node.func.value, *node.args], keywords=node.keywords), node)
        return node

    def visit_FunctionDef(self, node):
        self.generic_visit(node)
        node.decorator_list = [ast.Name(id='_trace_function', ctx=ast.Load())]
        return node

    def visit_While(self, node):
        self.generic_visit(node)
        node.body.insert(0, ast.Expr(value=ast.Call(func=ast.Name(id='_loop_tick', ctx=ast.Load()), args=[], keywords=[])))
        return node

    visit_For = visit_While


def run(source: str, *, api_version: int = 4) -> None:
    """Run inside Docker only, with unchanged API/action/function budgets."""
    tree = validate_source(source, api_version=api_version)
    api = MANIPULATION_API if api_version >= 6 else PERCEPTION_API if api_version == 5 else API
    builtin_names = BUILTINS + (('str',) if api_version >= 7 else ())
    import builtins
    namespace = {'__builtins__': {name: getattr(builtins, name) for name in builtin_names}}
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.asname or alias.name.split('.')[0]
                namespace[name] = importlib.import_module(alias.name if alias.asname else name)
        elif isinstance(node, ast.ImportFrom):
            module = importlib.import_module(node.module)
            for alias in node.names:
                namespace[alias.asname or alias.name] = getattr(module, alias.name)
    sequence = actions = invocations = iterations = 0
    stack = []

    def wire(value):
        if type(value) in (str, int, float, bool, type(None)):
            return value
        if isinstance(value, (list, tuple)):
            return [wire(v) for v in value] if len(value) <= 64 else {'type':type(value).__name__, 'length':len(value)}
        if isinstance(value, dict):
            return {str(k):wire(v) for k,v in value.items()} if len(value) <= 64 else {'type':'dict','length':len(value)}
        if type(value).__module__.startswith('numpy'):
            return wire(value.item()) if getattr(value, 'ndim', 1) == 0 else wire(value.tolist()) if value.size <= 64 else {'type':'ndarray','shape':list(value.shape)}
        return {'type':type(value).__name__}

    def emit(payload):
        line = json.dumps(payload, allow_nan=False)+'\n'
        if len(line.encode()) > 4096:
            raise ValueError('bridge/helper line limit')
        print(line, end='', flush=True)

    def api_call(name, *args):
        nonlocal sequence, actions
        sequence += 1
        actions += name in ACTIONS
        if sequence > 64 or actions > 32:
            raise ValueError('global API/action budget')
        emit(dict(id=sequence, method=name, args=[wire(a) for a in args]))
        line = sys.stdin.buffer.readline(4097)
        if not line.endswith(b'\n') or len(line) > 4096:
            raise ValueError('invalid bridge response')
        response = json.loads(line)
        if (not isinstance(response, dict) or type(response.get('id')) is not int
                or response['id'] != sequence or response.get('error') is not None or 'result' not in response):
            raise ValueError('bridge rejected request')
        return response['result']

    def loop_tick():
        nonlocal iterations
        iterations += 1
        if iterations > 128:
            raise ValueError('global loop iteration budget')

    def trace_function(function):
        @functools.wraps(function)
        def wrapped(*args):
            nonlocal invocations
            invocations += 1
            if invocations > 128 or len(stack) >= 8:
                raise ValueError('global function budget')
            call_id = invocations
            parent = stack[-1] if stack else None
            emit({'helper_event':dict(event='helper_enter', call_id=call_id, parent_call_id=parent,
                                      name=function.__name__, args=wire(args))})
            stack.append(call_id)
            result, error = None, None
            try:
                result = function(*args)
                return result
            except Exception as exc:
                error = type(exc).__name__+': '+str(exc)
                raise
            finally:
                stack.pop()
                emit({'helper_event':dict(event='helper_exit', call_id=call_id, parent_call_id=parent,
                                          name=function.__name__, result=wire(result), error=error)})
        return wrapped

    def pick_place(source_name, target_name):
        """One deterministic attempt using current public geometry, no recovery."""
        if type(source_name) is not str or type(target_name) is not str:
            raise ValueError('pick_place requires two object IDs')
        if source_name == target_name:
            raise ValueError('pick_place source and target must differ')
        source = api_call('get_object_info', source_name)
        target = api_call('get_object_info', target_name)
        plan = pick_place_plan(source, target)
        if actions + len(plan) > 32 or sequence + len(plan) > 64:
            raise ValueError('pick_place exceeds remaining API/action budget')
        for method, args in plan:
            api_call(method, *args)

    namespace.update({name:functools.partial(api_call, name) for name in api})
    if api_version >= 6:
        namespace['pick_place'] = trace_function(pick_place)
    def string_lower(value):
        if type(value) is not str:
            raise ValueError('lower() requires a string receiver')
        return value.lower()

    namespace.update(_trace_function=trace_function, _loop_tick=loop_tick,
                     _string_lower=string_lower)
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    tree = ast.fix_missing_locations(InstrumentWorkflow().visit(tree))
    exec(compile(tree, '<policy>', 'exec'), namespace)  # Contained worker process only.
    namespace['policy']()


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    try:
        payload = json.loads(sys.stdin.buffer.readline(100000))
        if payload.get('language_version') not in (4, 5, 6, 7, 8):
            raise ValueError('workflow worker requires language version 4 through 8')
        run(payload['source'], api_version=payload['language_version'])
    except Exception as exc:
        print(type(exc).__name__+': '+str(exc), file=sys.stderr)
        sys.exit(2)
