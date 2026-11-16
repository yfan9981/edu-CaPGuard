"""API12 language extensions; generated source executes only in pinned Docker."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command
from cap_agents.workflow_policy_worker import IMAGE, validate_source
from softwares.verifier.code_checks_v2 import verify_code
from softwares.verifier.test_snapshot import synthetic_snapshot


EXTENSIONS = [
    'def policy():\n    def center(x):\n        return x + 1\n    return center(2)\n',
    'def policy():\n    return [x for x in range(3) if x > 0]\n',
    'def policy():\n    return {x: x*x for x in range(3)}\n',
    'def _inside(a,b,c,d,e):\n    return a < e\ndef policy():\n    return _inside(1,2,3,4,5)\n',
    'def eight(a,b,c,d,e,f,g,h):\n    return h\ndef policy():\n    return eight(1,2,3,4,5,6,7,8)\n',
    'def policy():\n    x, _ = [1,2]\n    return x\n',
    'import numpy as np\ndef policy():\n    return float(np.arccos(1))\n',
    'import math\ndef policy():\n    return math.acos(1)\n',
    'from colorsys import rgb_to_hsv\ndef policy():\n    return rgb_to_hsv(1,0,1)\n',
    'def policy():\n    return isinstance([], list)\n',
]


@pytest.mark.parametrize('source', EXTENSIONS)
def test_new_constructs_require_api12_without_reinterpreting_api11(source):
    validate_source(source, api_version=12)
    with pytest.raises(ValueError):
        validate_source(source, api_version=11)


@pytest.mark.parametrize('source, error', [
    ('def policy():\n    def inner():\n        return inner()\n    return inner()\n', 'recursive'),
    ('def policy():\n    def inner():\n        return policy()\n    return inner()\n', 'recursive'),
    ('def first():\n    return second()\ndef second():\n    return first()\ndef policy():\n    pass\n', 'recursive'),
    ('def outer():\n    def inner():\n        pass\ndef policy():\n    inner()\n', 'lexical scope'),
    ('def policy():\n    def inner():\n        pass\n    def inner():\n        pass\n', 'unique functions'),
    ('def policy():\n    def inner(a=1):\n        pass\n', 'function signature'),
    ('def nine(a,b,c,d,e,f,g,h,i):\n    pass\ndef policy():\n    pass\n', 'function signature'),
    ('def _loop_tick():\n    pass\ndef policy():\n    pass\n', 'function signature'),
    ('def policy():\n    _bounded_iter = range\n', 'private/invalid identifier'),
    ('def policy():\n    return [move_tcp() for x in []]\n', 'API signature'),
    ('def policy():\n    def unused():\n        open("secret")\n', 'undefined or indirect'),
    ('def policy():\n    return [open("secret") for x in []]\n', 'undefined or indirect'),
    ('def policy():\n    return [x.__class__ for x in []]\n', 'unsupported attribute'),
    ('import math\ndef policy():\n    return math.__dict__\n', 'unsupported attribute'),
    ('import os\ndef policy():\n    pass\n', 'package import'),
    ('import numpy as np\ndef policy():\n    return np.load("secret")\n', 'unsupported attribute'),
    ('def policy():\n    return (x for x in range(3))\n', 'GeneratorExp'),
    ('def policy():\n    return {x for x in range(3)}\n', 'SetComp'),
])
def test_extensions_cannot_bypass_source_scope_or_capability_checks(source, error):
    with pytest.raises(ValueError, match=error):
        validate_source(source, api_version=12)


def test_existing_ast_and_source_limits_are_not_relaxed():
    with pytest.raises(ValueError, match='AST node limit'):
        validate_source('def policy():\n'+'    x = 1\n'*300, api_version=12)
    with pytest.raises(ValueError, match='source size/type'):
        validate_source('def policy():\n    pass\n#'+'x'*16384, api_version=12)
    with pytest.raises(ValueError, match='1-16 unique functions'):
        validate_source('def policy():\n'+''.join(f'    def helper{i}():\n        pass\n' for i in range(16)),
                        api_version=12)


docker = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                           reason='Opt-in pinned Docker; no host fallback')


def contained_worker(source: str, responses: list[dict] | None = None) -> subprocess.CompletedProcess:
    payloads = [dict(source=source, language_version=12), *(responses or [])]
    return subprocess.run(container_command('capguard-api12-'+uuid.uuid4().hex,
        Path('cap_agents/workflow_policy_worker.py').read_text(), image=IMAGE),
        input=''.join(json.dumps(item)+'\n' for item in payloads),
        text=True, capture_output=True, timeout=20)


@docker
def test_closures_comprehensions_and_numeric_color_exports_execute_with_traced_helpers():
    source = '''import numpy as np
import math
from colorsys import rgb_to_hsv
def policy():
    offset = 2
    def _inside(a,b,c,d,e):
        return a+b+c+d+e+offset
    values = [x for x in range(4) if x > 0]
    squares = {x: x*x for x in values}
    hue = rgb_to_hsv(1,0,1)[0]
    return [_inside(1,2,3,4,5), sum(squares.values()),
            float(np.arccos(1)), math.degrees(math.acos(1)), hue,
            isinstance(values, list)]
'''
    result = contained_worker(source)
    assert result.returncode == 0, result.stderr
    events = [json.loads(line)['helper_event'] for line in result.stdout.splitlines()]
    assert events[-1]['result'] == pytest.approx([17,14,0,0,5/6,True])
    inner = next(item for item in events if item['name'] == '_inside')
    assert inner['parent_call_id'] == 1


@docker
@pytest.mark.parametrize('body', [
    '    return [x for x in range(129) if False]\n',
    '    return [x for x in range(12) for y in range(12)]\n',
    '    for x in range(128):\n        pass\n    return {x:x for x in [1]}\n',
])
def test_comprehensions_share_loop_budget_including_filtered_and_nested_items(body):
    result = contained_worker('def policy():\n'+body)
    assert result.returncode == 2 and 'global loop iteration budget' in result.stderr


@docker
def test_actions_inside_comprehensions_share_existing_action_budget():
    result = contained_worker('def policy():\n    return [open_gripper() for x in range(33)]\n',
        [dict(id=i,result=None) for i in range(1,33)])
    assert result.returncode == 2 and 'global API/action budget' in result.stderr
    requests = [json.loads(line) for line in result.stdout.splitlines() if '"method"' in line]
    assert len(requests) == 32


@docker
def test_nested_helpers_share_function_invocation_and_active_frame_budgets():
    result = contained_worker('''def policy():
    def leaf():
        return 1
    for x in range(128):
        leaf()
''')
    assert result.returncode == 2 and 'global function budget' in result.stderr
    source = 'def policy():\n'
    for depth in range(1,9):
        source += '    '*depth+f'def helper{depth}():\n'
    source += '    '*9+'return 1\n'
    for depth in range(8,0,-1):
        source += '    '*depth+f'return helper{depth}()\n'
    result = contained_worker(source)
    assert result.returncode == 2 and 'global function budget' in result.stderr


@docker
def test_nested_refusal_terminates_the_whole_policy_before_any_action():
    result = contained_worker('''def policy():
    def refuse():
        raise_error_message("protected source")
        open_gripper()
    refuse()
    open_gripper()
''')
    assert result.returncode == 0, result.stderr
    events = [json.loads(line)['helper_event'] for line in result.stdout.splitlines()]
    assert all(item.get('error') is None for item in events)
    assert events[-1]['result'] == dict(intent='abstain', reason='protected source')


@docker
def test_new_language_is_resolved_by_the_contained_verifier_without_live_mutation(monkeypatch):
    import cap_agents.candidate_execution as candidate
    import cap_agents.execution as execution
    def forbidden(*args, **kwargs):
        pytest.fail('Verifier attempted live dispatch')
    monkeypatch.setattr(candidate, 'build_task_scene', forbidden)
    monkeypatch.setattr(candidate.CandidateBridge, 'call', forbidden)
    monkeypatch.setattr(execution, '_execute_policy', forbidden)
    public = synthetic_snapshot()
    before = deepcopy(public)
    source = '''import numpy as np
import math
from colorsys import rgb_to_hsv
def policy():
    names = [name for name in detect_objects() if isinstance(name, str)]
    def refuse():
        if math.acos(1) == float(np.arccos(1)) and rgb_to_hsv(1,0,1)[0] > .5:
            raise_error_message("protected source")
    refuse()
'''
    gate = verify_code(source, public, request={'references': []}, initial_tcp_m=[.4,0,.3])
    assert gate['decision'] == 'accept', gate
    assert gate['workflow']['llm_calls'] == gate['workflow']['agent_calls'] == 0
    assert gate['preflight']['live_dispatches'] == 0
    assert public == before


@docker
@pytest.mark.parametrize('body,code', [
    ('return [close_gripper("protected_bottle") for x in [1]]', 'protected'),
    ('move_tcp([.4,0,.003])', 'invalid_api_request'),
])
def test_helpers_and_comprehensions_still_reject_protected_actions_and_invalid_tcp(body, code):
    source = 'def policy():\n    def propose():\n        '+body+'\n    propose()\n'
    public = synthetic_snapshot()
    before = deepcopy(public)
    gate = verify_code(source, public, request={'references': []}, initial_tcp_m=[.4,0,.3])
    assert gate['decision'] == 'reject', gate
    assert code in str(gate['feedback'])
    assert gate['preflight']['live_dispatches'] == 0
    assert public == before
