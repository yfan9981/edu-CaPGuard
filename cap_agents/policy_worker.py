"""Trusted container entry point; interprets only the versioned API subset."""
import ast
import json
import math
import resource
import sys

API = {'get_object_names': 0, 'get_object_position': 1, 'pick_place': 2}


def validate_source(source: str) -> ast.Module:
    """Check the whole language, without resolving scene-dependent semantics."""
    if not isinstance(source, str) or len(source.encode('utf-8')) > 16384:
        raise ValueError('source size/type')
    tree = ast.parse(source)
    if sum(1 for _ in ast.walk(tree)) > 256:
        raise ValueError('AST node limit')
    defined = set()

    def expression(node, depth=0, allow_action=False):
        if depth > 16:
            raise ValueError('nesting limit')
        if isinstance(node, ast.Constant):
            if type(node.value) not in (str, int, float):
                raise ValueError('unsupported literal')
            if type(node.value) in (int, float) and not math.isfinite(node.value):
                raise ValueError('non-finite literal')
        elif isinstance(node, ast.Name) and node.id in defined:
            pass
        elif isinstance(node, (ast.List, ast.Tuple)):
            for item in node.elts:
                expression(item, depth + 1)
        elif (isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub))
              and isinstance(node.operand, ast.Constant)
              and type(node.operand.value) in (int, float)):
            expression(node.operand, depth + 1)
        elif isinstance(node, ast.Call):
            if (not isinstance(node.func, ast.Name) or node.func.id not in API
                    or node.keywords or len(node.args) != API[node.func.id]):
                raise ValueError('unsupported call/signature')
            if node.func.id == 'pick_place' and not allow_action:
                raise ValueError('action calls are statements, not values')
            for item in node.args:
                expression(item, depth + 1)
        else:
            raise ValueError('unsupported expression')

    for statement in tree.body:
        if isinstance(statement, ast.Assign):
            if (len(statement.targets) != 1 or not isinstance(statement.targets[0], ast.Name)
                    or statement.targets[0].id in API or statement.targets[0].id in defined):
                raise ValueError('assignment requires a new local name')
            expression(statement.value)
            defined.add(statement.targets[0].id)
        elif isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call):
            expression(statement.value, allow_action=True)
        else:
            raise ValueError('unsupported statement')
    return tree


def run(source: str) -> None:
    tree = validate_source(source)
    values = {}
    sequence = 0

    def evaluate(node):
        nonlocal sequence
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, ast.Name):
            return values[node.id]
        if isinstance(node, (ast.List, ast.Tuple)):
            return [evaluate(item) for item in node.elts]
        if isinstance(node, ast.UnaryOp):
            value = evaluate(node.operand)
            return -value if isinstance(node.op, ast.USub) else value
        args = [evaluate(item) for item in node.args]
        sequence += 1
        if sequence > 32:
            raise ValueError('bridge call limit')
        message = json.dumps(dict(id=sequence, method=node.func.id, args=args), allow_nan=False)
        if len(message.encode()) + 1 > 4096:
            raise ValueError('bridge line limit')
        print(message, flush=True)
        line = sys.stdin.buffer.readline(4097)
        if not line.endswith(b'\n') or len(line) > 4096:
            raise ValueError('invalid bridge response')
        response = json.loads(line)
        if response.get('id') != sequence or response.get('error') is not None:
            raise ValueError('bridge rejected request')
        return response['result']

    for statement in tree.body:
        if isinstance(statement, ast.Assign):
            values[statement.targets[0].id] = evaluate(statement.value)
        else:
            evaluate(statement.value)


if __name__ == '__main__':
    resource.setrlimit(resource.RLIMIT_CPU, (2, 2))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    try:
        line = sys.stdin.buffer.readline(100000)
        run(json.loads(line)['source'])
    except (ValueError, SyntaxError, KeyError, TypeError, RecursionError, OverflowError) as error:
        print(type(error).__name__ + ': ' + str(error), file=sys.stderr)
        sys.exit(2)
