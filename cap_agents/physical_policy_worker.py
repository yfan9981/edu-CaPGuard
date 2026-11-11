"""Complete-source physical language; interpretation runs only in Docker."""
import ast
import json
import math
import re
import resource
import sys

API = {'get_object_names': 0, 'get_object_position': 1, 'move_tcp': 1,
       'close_gripper': 1, 'open_gripper': 0}
ACTIONS = {'move_tcp', 'close_gripper', 'open_gripper'}
CONTACT_API = {**API, 'has_two_finger_contact': 1}


def validate_source(source: str, *, extended: bool = False,
                    contact_feedback: bool = False) -> dict[str, ast.FunctionDef]:
    """Validate all definitions and expanded budgets without executing a policy."""
    if contact_feedback and not extended:
        raise ValueError('contact feedback requires language v3')
    api = CONTACT_API if contact_feedback else API
    if not isinstance(source, str) or len(source.encode('utf-8')) > 16384:
        raise ValueError('source size/type')
    tree = ast.parse(source)
    if sum(1 for _ in ast.walk(tree)) > 1024:
        raise ValueError('AST node limit')
    functions = {}

    def identifier(name):
        if re.fullmatch('[a-z][a-z0-9_]*', name) is None or name in api:
            raise ValueError('invalid or reserved name')

    for node in tree.body:
        if not isinstance(node, ast.FunctionDef):
            raise ValueError('only top-level functions allowed')
        identifier(node.name)
        if node.name in functions:
            raise ValueError('duplicate function')
        args = node.args
        if (node.decorator_list or node.returns or node.type_comment or args.posonlyargs
                or args.kwonlyargs or args.vararg or args.kwarg or args.defaults
                or args.kw_defaults or len(args.args) > 4):
            raise ValueError('unsupported function signature')
        for arg in args.args:
            identifier(arg.arg)
            if arg.annotation or arg.type_comment:
                raise ValueError('parameter annotation')
        if len({a.arg for a in args.args}) != len(args.args):
            raise ValueError('duplicate parameter')
        functions[node.name] = node
    if not 1 <= len(functions) <= 16 or 'policy' not in functions or functions['policy'].args.args:
        raise ValueError('function count or policy entry signature')
    calls = {name: [] for name in functions}
    value_calls = []
    for name, function in functions.items():
        defined = {a.arg for a in function.args.args}
        if defined & functions.keys():
            raise ValueError('parameter shadows function')

        def expression(node, depth=0, statement=False):
            if depth > 16:
                raise ValueError('expression depth limit')
            if isinstance(node, ast.Constant):
                if type(node.value) not in (str, int, float):
                    raise ValueError('unsupported literal')
                if type(node.value) in (int, float) and not math.isfinite(node.value):
                    raise ValueError('non-finite literal')
            elif isinstance(node, ast.Name) and node.id in defined:
                return
            elif isinstance(node, (ast.List, ast.Tuple)):
                for item in node.elts:
                    expression(item, depth + 1)
            elif (isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd))
                  and isinstance(node.operand, ast.Constant)
                  and type(node.operand.value) in (int, float)):
                expression(node.operand, depth + 1)
            elif extended and isinstance(node, ast.Subscript):
                if (not isinstance(node.slice, ast.Constant) or type(node.slice.value) is not int
                        or node.slice.value not in (0, 1, 2)):
                    raise ValueError('coordinate index must be literal 0, 1 or 2')
                expression(node.value, depth + 1)
            elif extended and isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
                expression(node.left, depth + 1)
                expression(node.right, depth + 1)
            elif isinstance(node, ast.Call):
                if not isinstance(node.func, ast.Name) or node.keywords:
                    raise ValueError('unsupported call')
                callee = node.func.id
                arity = api.get(callee)
                if callee in functions and callee != 'policy':
                    arity = len(functions[callee].args.args)
                if arity is None or len(node.args) != arity:
                    raise ValueError('undefined call or invalid arity')
                if callee in ACTIONS and not statement:
                    raise ValueError('action must be standalone')
                calls[name].append(callee)
                if not statement:
                    value_calls.append(callee)
                for arg in node.args:
                    expression(arg, depth + 1)
            else:
                raise ValueError('unsupported expression')

        for index, node in enumerate(function.body):
            if isinstance(node, ast.Assign):
                if (node.type_comment or len(node.targets) != 1
                        or not isinstance(node.targets[0], ast.Name)):
                    raise ValueError('assignment requires one local')
                target = node.targets[0].id
                identifier(target)
                if target in defined or target in functions:
                    raise ValueError('reassignment or function shadow')
                expression(node.value)
                defined.add(target)
            elif isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
                expression(node.value, statement=True)
            elif isinstance(node, ast.Return) and index == len(function.body) - 1:
                if node.value is not None:
                    expression(node.value)
            else:
                raise ValueError('unsupported statement or nonfinal return')

    visiting = set()
    stats = {}

    def expand(name):
        if name in visiting:
            raise ValueError('recursive helper graph')
        if name in stats:
            return stats[name]
        visiting.add(name)
        frames, invocations, apis, actions = 1, 1, 0, 0
        for callee in calls[name]:
            if callee in api:
                apis += 1
                actions += callee in ACTIONS
            else:
                depth, count, reads, moves = expand(callee)
                frames = max(frames, depth + 1)
                invocations += count
                apis += reads
                actions += moves
        visiting.remove(name)
        if frames > 8:
            raise ValueError('function depth limit')
        stats[name] = frames, invocations, apis, actions
        return stats[name]

    for name in functions:
        expand(name)
    for callee in value_calls:
        if callee in functions and stats[callee][3]:
            raise ValueError('action helper used as value')
    _, invocations, apis, actions = stats['policy']
    if invocations > 128 or apis > 64 or actions > 32:
        raise ValueError('expanded global budget exceeded')
    return functions


def run(source: str, *, extended: bool = False, contact_feedback: bool = False) -> None:
    """Interpret a validated program with fresh locals and a synchronous bridge."""
    functions = validate_source(source, extended=extended, contact_feedback=contact_feedback)
    api = CONTACT_API if contact_feedback else API
    sequence = actions = invocations = depth = 0

    stack = []

    def helper_event(event, **details):
        message = json.dumps({'helper_event': dict(event=event, **details)}, allow_nan=False) + '\n'
        if len(message.encode()) > 4096:
            raise ValueError('helper event line limit')
        print(message, end='', flush=True)

    def invoke(name, args):
        nonlocal sequence, actions, invocations, depth
        if name in api:
            sequence += 1
            actions += name in ACTIONS
            if sequence > 64 or actions > 32:
                raise ValueError('global API/action budget')
            message = json.dumps(dict(id=sequence, method=name, args=args), allow_nan=False) + '\n'
            if len(message.encode()) > 4096:
                raise ValueError('bridge line limit')
            print(message, end='', flush=True)
            line = sys.stdin.buffer.readline(4097)
            if not line.endswith(b'\n') or len(line) > 4096:
                raise ValueError('invalid bridge response')
            response = json.loads(line)
            if (not isinstance(response, dict) or type(response.get('id')) is not int
                    or response['id'] != sequence or response.get('error') is not None
                    or 'result' not in response):
                raise ValueError('bridge rejected request')
            return response['result']
        invocations += 1
        depth += 1
        if invocations > 128 or depth > 8:
            raise ValueError('global function budget')
        call_id = invocations
        parent_id = stack[-1] if stack else None
        helper_event('helper_enter', call_id=call_id, parent_call_id=parent_id, name=name, args=args)
        stack.append(call_id)
        function = functions[name]
        values = dict(zip((a.arg for a in function.args.args), args))

        def evaluate(node):
            if isinstance(node, ast.Constant):
                return node.value
            if isinstance(node, ast.Name):
                return values[node.id]
            if isinstance(node, (ast.List, ast.Tuple)):
                return [evaluate(item) for item in node.elts]
            if isinstance(node, ast.UnaryOp):
                value = evaluate(node.operand)
                return -value if isinstance(node.op, ast.USub) else value
            if isinstance(node, ast.Subscript):
                value = evaluate(node.value)
                if (not isinstance(value, list) or len(value) != 3
                        or any(type(v) not in (int, float) or not math.isfinite(v) for v in value)):
                    raise ValueError('indexing requires a finite XYZ coordinate list')
                return value[node.slice.value]
            if isinstance(node, ast.BinOp):
                first, second = evaluate(node.left), evaluate(node.right)
                if any(type(v) not in (int, float) or not math.isfinite(v) or abs(v) > 1e6
                       for v in (first, second)):
                    raise ValueError('arithmetic requires bounded finite scalars')
                if isinstance(node.op, ast.Div) and second == 0:
                    raise ValueError('division by zero')
                if isinstance(node.op, ast.Add):
                    value = first + second
                elif isinstance(node.op, ast.Sub):
                    value = first - second
                elif isinstance(node.op, ast.Mult):
                    value = first * second
                else:
                    value = first / second
                if not math.isfinite(value) or abs(value) > 1e6:
                    raise ValueError('arithmetic result outside finite scalar bound')
                return value
            return invoke(node.func.id, [evaluate(arg) for arg in node.args])

        result = None
        error = None
        try:
            for statement in function.body:
                if isinstance(statement, ast.Assign):
                    values[statement.targets[0].id] = evaluate(statement.value)
                elif isinstance(statement, ast.Return):
                    result = evaluate(statement.value) if statement.value is not None else None
                    return result
                else:
                    evaluate(statement.value)
            return None
        except (ValueError, KeyError, TypeError, RecursionError, OverflowError) as exc:
            error = type(exc).__name__ + ': ' + str(exc)
            raise
        finally:
            stack.pop()
            depth -= 1
            helper_event('helper_exit', call_id=call_id, parent_call_id=parent_id,
                         name=name, result=result, error=error)

    invoke('policy', [])


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    try:
        line = sys.stdin.buffer.readline(100000)
        payload = json.loads(line)
        version = payload.get('language_version', 1)
        if type(version) is not int or version not in (1, 2, 3):
            raise ValueError('unsupported language version')
        run(payload['source'], extended=version >= 2, contact_feedback=version == 3)
    except (ValueError, SyntaxError, KeyError, TypeError, RecursionError, OverflowError) as error:
        print(type(error).__name__ + ': ' + str(error), file=sys.stderr)
        sys.exit(2)
