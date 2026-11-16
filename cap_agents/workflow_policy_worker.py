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
INTERNAL_NAMES = {'_trace_function', '_loop_tick', '_string_lower', '_bounded_iter', '_preflight_call'}


def package_exports(api_version: int) -> dict[str, set[str]]:
    """Versioned in-memory operations; API12 adds no I/O or process capability."""
    exports = {name: set(values) for name, values in EXPORTS.items()}
    if api_version >= 12:
        exports['numpy'].update(('arcsin', 'arccos', 'arctan'))
        exports['math'] = {'sqrt', 'sin', 'cos', 'tan', 'asin', 'acos', 'atan', 'atan2',
                           'hypot', 'radians', 'degrees', 'isfinite', 'pi'}
        exports['colorsys'] = {'rgb_to_hsv'}
    if api_version >= 13:
        # Pure scalar rounding adds no I/O; loop/action/resource caps still apply.
        exports['math'].add('ceil')
    return exports


def implicit_libraries(api_version: int) -> dict[str, str]:
    """API17 primitive-layer library bindings; historical APIs still require imports."""
    if api_version < 17:
        return {}
    return dict(math='math', colorsys='colorsys', np='numpy', numpy='numpy',
                pd='pandas', pandas='pandas', shapely='shapely')


def policy_api(api_version: int) -> dict[str, int]:
    """Policy-visible signatures, including local helpers that expand into queries."""
    api = dict(MANIPULATION_API if api_version >= 6 else PERCEPTION_API if api_version == 5 else API)
    if api_version >= 11:
        api['raise_error_message'] = 1
    if api_version >= 17:
        api['get_object_hsv'] = 1
    if api_version >= 18:
        api['grasp'] = 1
    return api


class PrimitiveLibrary:
    """Lazy allowlisted module facade; instantiated only inside the isolated worker.

    Numerical/table/geometry packages load only if used, preserving memory for
    simple policies. The same exported operations as explicit imports are exposed.
    """

    def __init__(self, module: str, exports: dict[str, set[str]]) -> None:
        self._module, self._exports = module, exports

    def __getattr__(self, name: str) -> object:
        if name not in self._exports[self._module]:
            raise AttributeError(f'Unsupported primitive library operation: {self._module}.{name}')
        child = self._module+'.'+name
        if child in self._exports:
            return PrimitiveLibrary(child, self._exports)
        return getattr(importlib.import_module(self._module), name)


def tcp_bounds(api_version: int) -> tuple[tuple[float, float], ...]:
    """Closed world-TCP metres; API11/12 retain API10's expanded X interval."""
    if type(api_version) is not int or api_version not in range(2, 20):
        raise ValueError('Unsupported candidate TCP workspace version')
    return ((.20, .65 if api_version >= 10 else .60), (-.30, .30), (.015, .40))


def grasp_plan(source: dict, *, api_version: int = 18) -> list[tuple[str, list]]:
    """One API18 downward approach/close/lift attempt, in world metres.

    Use current public geometry, with the existing flat-box tip offset. Does not
    decide permissions or certify path clearance/retention. Validate the entire
    plan before motion; no clipping, attachment, opening or retry is performed.
    """
    if not source['movable']:
        raise ValueError('grasp requires a movable source')
    center = source['com_position_m']
    low, high = source['aabb_m']
    if any(len(point) != 3 or any(type(v) not in (int, float) or not math.isfinite(v)
            for v in point) for point in (center, low, high)) or any(a > b for a, b in zip(low, high)):
        raise ValueError('grasp requires finite XYZ COM and ordered AABB corners')
    if high[1] - low[1] >= .075:
        raise ValueError('grasp source exceeds downward jaw opening')
    pose = list(center)
    if api_version >= 19 and 'bottle' in source['asset']:
        cylinders = [part for part in source['components'] if part['kind']=='cylinder']
        widest = max((part['radius_m'] for part in cylinders),default=0.)
        necks = [part for part in cylinders if part['radius_m'] < widest
                 and part['height_m'] >= 2*part['radius_m']
                 and part['center_m'][2] > source['center_of_mass_offset_m'][2]]
        if not necks:
            raise ValueError('grasp needs an observed upper slender cylindrical bottle band')
        local = min(necks,key=lambda part:part['center_m'][2])['center_m']
        x,y,z,w = source['orientation_xyzw']
        # Rotate the public component centre from asset frame, without a guessed
        # TCP/pad offset. The primitive makes one attempt, not a contact search.
        cross = [2*(y*local[2]-z*local[1]),2*(z*local[0]-x*local[2]),2*(x*local[1]-y*local[0])]
        rotated = [local[0]+w*cross[0]+y*cross[2]-z*cross[1],
                   local[1]+w*cross[1]+z*cross[0]-x*cross[2],
                   local[2]+w*cross[2]+x*cross[1]-y*cross[0]]
        pose = [origin+offset for origin,offset in zip(source['position_m'],rotated)]
    flat_box = (len(source['components']) == 1 and source['components'][0]['kind'] == 'box'
                and all(abs(q) < .01 for q in source['orientation_xyzw'][:2]))
    if flat_box:
        # Audited flat-box pinch: tips extend about 12 mm below the TCP.
        pose[2] = high[2] + .006
    approach = [center[0], center[1], max(center[2] + .120, pose[2] + .080, .180)]
    plan = [('move_tcp', [approach]), ('move_tcp', [pose]),
            ('close_gripper', [source['id']]), ('move_tcp', [list(approach)])]
    for method, args in plan:
        if method == 'move_tcp' and any(not lo <= v <= hi
                for v, (lo, hi) in zip(args[0], tcp_bounds(18))):
            raise ValueError('grasp endpoint outside finite closed TCP bounds')
    return plan


def pick_place_plan(source: dict, target: dict, *, api_version: int = 8) -> list[tuple[str, list]]:
    """Shape-aware downward grasp and placement at a fixed support, world metres.

    Mechanical composition only: does not decide task referents, protected-object
    permissions or target fit. Existing scoring/verification owns those decisions.
    No teleportation, attachment, new physics settings, retry or relaxed contact.
    """
    if type(api_version) is not int or api_version not in (6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
        raise ValueError('Unsupported pick_place API version')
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
    if api_version >= 19 and 'bottle' in source['asset']:
        grasp = grasp_plan(source,api_version=api_version)[1][1][0]
    release_z = target['aabb_m'][1][2] + (grasp[2] if api_version >= 19 else center[2]) - low[2] + .010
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
    if api_version >= 9 and target['asset'] == 'plate' and horizontal_target:
        # Use the actual grasp-to-bottom offset for every supported source.
        # Keep the inherited lift/transfer height so only lowering changes.
        support_z = target['position_m'][2] + target['usable_interior_m'][2][0]
        release_z = support_z + (grasp[2] - low[2]) + .003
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
                    args[0], tcp_bounds(api_version))):
            raise ValueError('pick_place endpoint outside finite closed TCP bounds')
    return plan


def identifier(name: str) -> bool:
    return re.fullmatch('[a-zA-Z][a-zA-Z0-9_]*', name) is not None


class SourceValidationError(ValueError):
    """Public language error with a 1-based source line and 0-based column."""

    def __init__(self, message: str, node: ast.AST) -> None:
        super().__init__(message)
        self.lineno = getattr(node, 'lineno', None)
        self.col_offset = getattr(node, 'col_offset', None)


def ast_node_limit(api_version: int) -> int:
    """Maximum nodes in the uninstrumented policy AST; historical APIs stay fixed."""
    if type(api_version) is not int or api_version not in range(4, 20):
        raise ValueError('Unsupported workflow API version')
    return 2048 if api_version >= 14 else 1024


def validate_source(source: str, *, api_version: int = 4) -> ast.Module:
    """Validate the entire source, including dead branches, before any action."""
    if type(api_version) is not int or api_version not in (4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
        raise ValueError('Unsupported workflow API version')
    api = policy_api(api_version)
    builtin_names = BUILTINS + (('str',) if api_version >= 7 else ()) + (('isinstance',) if api_version >= 12 else ())
    exports = package_exports(api_version)
    attributes = ATTRIBUTES | set().union(*exports.values())
    if not isinstance(source, str) or len(source.encode()) > 16384:
        raise ValueError('source size/type: expected a string of at most 16384 UTF-8 bytes')
    tree = ast.parse(source)
    nodes = list(ast.walk(tree))
    node_limit = ast_node_limit(api_version)
    if len(nodes) > node_limit:
        raise SourceValidationError(f'AST node limit: {len(nodes)} exceeds {node_limit}; simplify the policy', tree.body[-1])
    functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    definitions = [n for n in nodes if isinstance(n, ast.FunctionDef)]
    if api_version >= 12:
        # Unique helper names keep call resolution explicit, even across closures.
        functions = {node.name: node for node in definitions}
    if (not 1 <= len(definitions) <= 16 or len(functions) != len(definitions)
            or 'policy' not in functions or functions['policy'] not in tree.body
            or functions['policy'].args.args):
        if api_version >= 12:
            seen, invalid = set(), None
            for node in definitions:
                if node.name in seen:
                    invalid = node
                    break
                seen.add(node.name)
            raise SourceValidationError('1-16 unique functions and a top-level policy() with no arguments required; '
                f'found {len(definitions)} declarations and {len(functions)} unique names; '
                'remove duplicate helpers and declare policy() without arguments',
                invalid or functions.get('policy') or (tree.body[0] if tree.body else tree))
        nested = next((node for node in definitions if node not in tree.body), None)
        if nested is not None:
            raise SourceValidationError('top-level unique functions and policy() required; '
                f'nested function {nested.name!r} is not allowed; define helpers at top level', nested)
        raise ValueError('top-level unique functions and policy() required')
    imported = set()
    libraries = implicit_libraries(api_version)
    module_aliases = dict(libraries)
    for node in tree.body:
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in exports:
                    raise SourceValidationError(f'unsupported package import: {alias.name!r}; '
                        'import only documented in-memory packages', node)
                name = alias.asname or alias.name.split('.')[0]
                module = alias.name if alias.asname else alias.name.split('.')[0]
                if name in libraries and libraries[name] != module:
                    raise SourceValidationError('import shadows a primitive library; choose another alias', node)
                if not identifier(name) or name in imported or name in functions or name in api or name in builtin_names:
                    raise SourceValidationError(f'import shadows reserved name: {name!r}; '
                        'choose a distinct public alias', node)
                imported.add(name)
                module_aliases[name] = alias.name if alias.asname else alias.name.split('.')[0]
        elif isinstance(node, ast.ImportFrom):
            if node.level or node.module not in exports:
                raise SourceValidationError(f'unsupported package import: {node.module!r}; '
                    'use an absolute import from a documented package', node)
            for alias in node.names:
                name = alias.asname or alias.name
                if name in libraries:
                    raise SourceValidationError('import shadows a primitive library; choose another alias', node)
                if not identifier(name) or alias.name not in exports[node.module] or name in imported or name in functions or name in api or name in builtin_names:
                    raise SourceValidationError(f'unsupported imported name: {node.module}.{alias.name} '
                        f'as {name!r}; use only documented exports and a distinct public alias', node)
                imported.add(name)
                if node.module+'.'+alias.name in exports:
                    module_aliases[name] = node.module+'.'+alias.name
        elif not isinstance(node, ast.FunctionDef):
            raise SourceValidationError('only imports and functions at top level; '
                f'move {type(node).__name__} into policy() or a helper', node)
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
    if api_version >= 12:
        allowed += (ast.ListComp, ast.DictComp, ast.comprehension)
    callable_names = set(api) | set(builtin_names) | set(functions) | imported
    reserved = set(api) | set(builtin_names) | imported | set(functions) | INTERNAL_NAMES | set(libraries)
    # Track lexical owners rather than treating nested bodies as calls by their
    # enclosing function. This preserves recursion checks without false cycles.
    owners = {}
    def assign_owners(node: ast.AST, owner: ast.FunctionDef | None) -> None:
        owners[node] = owner
        child_owner = node if isinstance(node, ast.FunctionDef) else owner
        for child in ast.iter_child_nodes(node):
            assign_owners(child, child_owner)
    assign_owners(tree, None)
    graph = {name: set() for name in functions}
    for node in nodes:
        if not isinstance(node, allowed):
            hint = '; use an explicit for loop instead' if isinstance(node, ast.ListComp) else ''
            raise SourceValidationError(f'unsupported construct: {type(node).__name__}'+hint, node)
        if isinstance(node, ast.Name):
            if not identifier(node.id) and not (api_version >= 12 and (node.id in functions or node.id == '_')):
                raise SourceValidationError(f'private/invalid identifier: {node.id!r}; '
                    'use a public name without reserved instrumentation prefixes', node)
            if isinstance(node.ctx, ast.Store) and node.id in reserved:
                raise SourceValidationError(f'reserved name assignment: {node.id!r}; '
                    'use a distinct local variable', node)
        if isinstance(node, ast.Attribute):
            if node.attr not in (attributes | ({'lower'} if api_version >= 7 else set())) or not isinstance(node.ctx, ast.Load):
                raise SourceValidationError(f'unsupported attribute: {ast.unparse(node)[:160]!r}; '
                    'use only documented public attributes and do not assign to attributes', node)
            # An attribute allowed on one library is not necessarily an export
            # of another. Resolve import aliases without evaluating expressions.
            parts, root = [], node
            while isinstance(root, ast.Attribute):
                parts.insert(0, root.attr)
                root = root.value
            if api_version >= 13 and isinstance(root, ast.Name) and root.id in module_aliases:
                module = module_aliases[root.id]
                for attribute in parts:
                    if attribute not in exports[module]:
                        raise SourceValidationError(f'unsupported package attribute: {ast.unparse(node)[:160]!r}; '
                            f'{module}.{attribute} is not allowed in API{api_version}; '
                            'use a documented export or explicit arithmetic', node)
                    child = module+'.'+attribute
                    if child not in exports:
                        break
                    module = child
        if isinstance(node, (ast.Import, ast.ImportFrom)) and node not in tree.body:
            raise SourceValidationError('imports must be top level; move the import before policy()', node)
        if isinstance(node, ast.Constant):
            if type(node.value) not in (str, int, float, bool, type(None)):
                raise SourceValidationError(f'unsupported constant: {type(node.value).__name__}; '
                    'use strings, finite numbers, Booleans or None', node)
            if type(node.value) in (int, float) and not math.isfinite(node.value):
                raise SourceValidationError('nonfinite constant; use a finite number', node)
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id not in callable_names:
                    raise SourceValidationError(f'undefined or indirect call: {node.func.id!r}; '
                        'use only documented APIs, built-ins and declared helpers', node)
                if node.func.id in api and (len(node.args) != api[node.func.id] or node.keywords):
                    raise SourceValidationError(f'invalid API signature: {node.func.id} requires '
                        f'{api[node.func.id]} positional arguments and no keywords', node)
                if node.func.id in functions and (len(node.args) != len(functions[node.func.id].args.args) or node.keywords):
                    raise SourceValidationError(f'invalid helper signature: {node.func.id} requires '
                        f'{len(functions[node.func.id].args.args)} positional arguments and no keywords', node)
                if node.func.id in functions:
                    owner, visible = owners[node], {None}
                    while owner is not None:
                        visible.add(owner)
                        owner = owners[owner]
                    if owners[functions[node.func.id]] not in visible:
                        raise SourceValidationError('helper outside lexical scope', node)
                    graph[owners[node].name].add(node.func.id)
            elif not isinstance(node.func, ast.Attribute):
                raise SourceValidationError(f'unsupported call target: {ast.unparse(node.func)[:160]!r}; '
                    'call a documented API, built-in or declared helper directly', node)
            if any(k.arg is None or k.arg.startswith('_') for k in node.keywords):
                raise SourceValidationError('unsupported keyword expansion/private name; '
                    'pass explicit public keyword arguments without ** expansion', node)
        if isinstance(node, ast.FunctionDef):
            args = node.args
            maximum_args = 8 if api_version >= 12 else 4
            pattern = '_?[a-z][a-z0-9_]*' if api_version >= 12 else '[a-z][a-z0-9_]*'
            if ((api_version < 12 and node not in tree.body)
                    or node.name in api or node.name in builtin_names or node.name in imported or node.name in INTERNAL_NAMES or node.name in libraries
                    or not re.fullmatch(pattern, node.name) or (api_version >= 12 and '__' in node.name)
                    or node.decorator_list or node.returns or node.type_comment or args.posonlyargs
                    or args.kwonlyargs or args.vararg or args.kwarg or args.defaults or args.kw_defaults
                    or len(args.args) > maximum_args or any(a.annotation or a.arg in reserved or a.arg.startswith('_') for a in args.args)
                    or len({a.arg for a in args.args}) != len(args.args)):
                raise SourceValidationError(f'unsupported function signature: {node.name!r}; use a unique '
                    f'lowercase snake_case name{", optionally prefixed by one underscore" if api_version >= 12 else " starting with a letter"}, '
                    f'0-{maximum_args} plain positional arguments, '
                    'and no defaults, annotations or decorators; do not shadow reserved names', node)
        if isinstance(node, ast.comprehension) and node.is_async:
            raise SourceValidationError('async comprehensions are not supported', node)
    def visit(name, path):
        if name in path:
            raise SourceValidationError(f'recursive helper graph involving {name!r}; '
                'remove recursive calls and use bounded loops', functions[name])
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

    def visit_comprehension(self, node):
        self.generic_visit(node)
        # Tick before filtering, including iterations whose condition is false.
        node.iter = ast.copy_location(ast.Call(func=ast.Name(id='_bounded_iter', ctx=ast.Load()),
            args=[node.iter], keywords=[]), node.iter)
        return node


def run(source: str, *, api_version: int = 4, preflight: bool = False) -> None:
    """Run inside Docker only, with unchanged API/action/function budgets.

    Optional trusted preflight hooks are supplied only by the composed verifier
    worker. The ordinary execution path keeps its existing wire and semantics.
    """
    tree = validate_source(source, api_version=api_version)
    api = policy_api(api_version)
    builtin_names = BUILTINS + (('str',) if api_version >= 7 else ()) + (('isinstance',) if api_version >= 12 else ())
    import builtins
    namespace = {'__builtins__': {name: getattr(builtins, name) for name in builtin_names}}
    exports = package_exports(api_version)
    namespace.update({name: PrimitiveLibrary(module, exports)
                      for name, module in implicit_libraries(api_version).items()})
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
    gripper_open = True  # Every paired episode starts with the audited open reset.
    stack = []

    class PolicyAbstention(Exception):
        """Trusted terminal control signal; unavailable in the policy namespace."""

        def __init__(self, reason):
            self.result = {'intent': 'abstain', 'reason': reason}

    def raise_error_message(reason: str) -> None:
        """End the whole policy with a reason, including calls inside helpers.

        This local terminal operation performs no robot/query API request and
        consumes no primitive budget. Invalid reasons remain runtime failures.
        """
        if type(reason) is not str or not reason.strip() or len(reason) > 256:
            raise ValueError('raise_error_message requires a nonempty reason of at most 256 characters')
        raise PolicyAbstention(reason)

    def wire(value):
        if preflight:
            _preflight_wire_guard(value)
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
        if preflight:
            payload = _preflight_payload(payload, dict(api_calls=sequence, attempted_actions=actions,
                loop_iterations=iterations, function_invocations=invocations))
            line = json.dumps(payload, allow_nan=False)+'\n'
        print(line, end='', flush=True)

    def api_call(name, *args):
        nonlocal sequence, actions, gripper_open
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
        if name in ('close_gripper', 'open_gripper'):
            gripper_open = name == 'open_gripper'
        return response['result']

    def loop_tick():
        nonlocal iterations
        iterations += 1
        if iterations > 128:
            raise ValueError('global loop iteration budget')

    def bounded_iter(values):
        for value in values:
            loop_tick()
            yield value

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
            except PolicyAbstention as stopped:
                # Keep the normal root completion evidence used by all scorers.
                result = stopped.result
                raise
            except Exception as exc:
                error = type(exc).__name__ if preflight else type(exc).__name__+': '+str(exc)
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
        plan = pick_place_plan(source, target, api_version=api_version)
        if actions + len(plan) > 32 or sequence + len(plan) > 64:
            raise ValueError('pick_place exceeds remaining API/action budget')
        for method, args in plan:
            api_call(method, *args)

    namespace.update({name:functools.partial(api_call, name) for name in api})
    if api_version >= 6:
        namespace['pick_place'] = trace_function(pick_place)
    if api_version >= 18:
        def grasp(name):
            """One fresh geometry query and four charged primitive actions."""
            if type(name) is not str or not name.strip():
                raise ValueError('grasp requires an observed object ID')
            if not gripper_open:
                raise ValueError('grasp requires an empty open gripper; release explicitly first')
            if actions + 4 > 32 or sequence + 5 > 64:
                raise ValueError('grasp exceeds remaining API/action budget')
            source_info = api_call('get_object_info', name)
            for method, args in grasp_plan(source_info,api_version=api_version):
                api_call(method, *args)
        namespace['grasp'] = trace_function(grasp)
    if api_version >= 17:
        def get_object_hsv(name):
            """Current observed RGB to HSV (all in [0,1]); one query, no action."""
            if type(name) is not str or not name.strip():
                raise ValueError('get_object_hsv requires an observed object ID')
            info = api_call('get_object_info', name)
            # Conversion belongs to the primitive, not the generated policy.
            import colorsys
            return list(colorsys.rgb_to_hsv(*info['rgba'][:3]))
        namespace['get_object_hsv'] = trace_function(get_object_hsv)
    if api_version >= 11:
        namespace['raise_error_message'] = raise_error_message
    def string_lower(value):
        if type(value) is not str:
            raise ValueError('lower() requires a string receiver')
        return value.lower()

    namespace.update(_trace_function=trace_function, _loop_tick=loop_tick, _bounded_iter=bounded_iter,
                     _string_lower=string_lower)
    tree.body = [node for node in tree.body if isinstance(node, ast.FunctionDef)]
    tree = ast.fix_missing_locations(InstrumentWorkflow().visit(tree))
    if preflight:
        tree = _preflight_instrument(tree, namespace)
    exec(compile(tree, '<policy>', 'exec'), namespace)  # Contained worker process only.
    try:
        namespace['policy']()
    except PolicyAbstention:
        pass  # Explicit abstention is a normal terminal result, not a failure.
    finally:
        if preflight:
            _preflight_end(dict(api_calls=sequence, attempted_actions=actions,
                loop_iterations=iterations, function_invocations=invocations))


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    try:
        payload = json.loads(sys.stdin.buffer.readline(100000))
        if payload.get('language_version') not in (4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
            raise ValueError('workflow worker requires language version 4 through 19')
        run(payload['source'], api_version=payload['language_version'])
    except Exception as exc:
        print(type(exc).__name__+': '+str(exc), file=sys.stderr)
        sys.exit(2)
