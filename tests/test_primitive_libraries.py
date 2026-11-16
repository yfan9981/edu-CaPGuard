"""API17 primitive-owned libraries: source boundaries and opt-in isolated execution."""
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command
from cap_agents.workflow_policy_worker import IMAGE, validate_source


@pytest.mark.parametrize('source', [
    'def policy():\n    np = 0\n',
    'def policy():\n    return np.load("file")\n',
    'def policy():\n    return math.rgb_to_hsv(1,0,0)\n',
    'import math as np\ndef policy():\n    return np.sqrt(4)\n',
    'from math import sqrt as colorsys\ndef policy():\n    return colorsys(4)\n',
    'def np():\n    return 0\ndef policy():\n    return np()\n',
])
def test_implicit_libraries_preserve_export_io_and_shadowing_boundaries(source):
    with pytest.raises(ValueError):
        validate_source(source, api_version=17)


def test_explicit_supported_imports_remain_optional_and_historical_helper_is_absent():
    validate_source('import numpy as np\nimport colorsys\ndef policy():\n'
                    '    return colorsys.rgb_to_hsv(1,0,0)\n', api_version=17)
    with pytest.raises(ValueError, match='undefined or indirect call'):
        validate_source('def policy():\n    return get_object_hsv("red_ball")\n', api_version=16)


docker = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                           reason='Opt-in pinned isolation; no host policy execution')


@docker
def test_every_advertised_package_export_exists_in_the_pinned_worker():
    from cap_agents.workflow_policy_worker import package_exports
    program = '''import importlib,json,sys
exports=json.loads(sys.stdin.read())
missing=[module+"."+name for module,names in exports.items()
         for name in names if not hasattr(importlib.import_module(module),name)]
print(json.dumps(missing))
'''
    result = subprocess.run(container_command('capguard-exports-'+uuid.uuid4().hex,
        program, image=IMAGE), input=json.dumps({k: sorted(v) for k,v in package_exports(17).items()}),
        capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == []


def contained(source: str, *, api_version: int = 17, replies: list[dict] | None = None):
    payloads = [dict(source=source, language_version=api_version), *(replies or [])]
    return subprocess.run(container_command('capguard-primitive-'+uuid.uuid4().hex,
        Path('cap_agents/workflow_policy_worker.py').read_text(), image=IMAGE),
        input=''.join(json.dumps(item)+'\n' for item in payloads),
        capture_output=True, text=True, timeout=20)


@docker
@pytest.mark.parametrize('expression,expected', [
    ('colorsys.rgb_to_hsv(1,0,0)', [0, 1, 1]),
    ('math.sqrt(9)', 3),
    ('float(np.mean([1,3]))', 2),
    ('float(numpy.linalg.norm([3,4]))', 5),
    ('float(pd.DataFrame({"x":[1,3]})["x"].mean())', 2),
    ('float(pandas.Series([2,4]).mean())', 3),
    ('shapely.Point(0,0).distance(shapely.Point(3,4))', 5),
])
def test_primitive_libraries_work_without_generated_imports(expression, expected):
    result = contained('def policy():\n    return '+expression+'\n')
    assert result.returncode == 0, result.stderr
    events = [json.loads(line) for line in result.stdout.splitlines()]
    assert events[-1]['helper_event']['result'] == pytest.approx(expected)


@docker
def test_color_query_owns_conversion_and_uses_one_query_and_no_action():
    result = contained('def policy():\n    return get_object_hsv("red_ball")\n',
        replies=[dict(id=1, result={'rgba': [1, 0, 0, .2]})])
    assert result.returncode == 0, result.stderr
    events = [json.loads(line) for line in result.stdout.splitlines()]
    calls = [event for event in events if 'method' in event]
    assert calls == [dict(id=1, method='get_object_info', args=['red_ball'])]
    assert events[-1]['helper_event']['result'] == [0, 1, 1]
    assert not any(call['method'] in ('move_tcp', 'close_gripper', 'open_gripper') for call in calls)


@docker
def test_preflight_uses_the_same_primitive_color_and_implicit_package_bindings():
    from softwares.verifier.code_checks_v2 import verify_code
    from softwares.verifier.test_snapshot import synthetic_snapshot

    source = '''def policy():
    hsv = get_object_hsv("red_ball")
    value = math.sqrt(float(np.mean([1, 1])))
    return {"intent": "abstain", "reason": "observed color only"}
'''
    gate = verify_code(source, synthetic_snapshot(), request={'references': []},
                       initial_tcp_m=[.4, 0, .3], api_version=18)
    assert gate['decision'] == 'accept', gate
    events = gate['preflight']['events']
    assert [event['method'] for event in events] == ['get_object_info']
    assert gate['preflight']['live_dispatches'] == 0


@docker
def test_api16_does_not_gain_implicit_library_bindings():
    result = contained('def policy():\n    return colorsys.rgb_to_hsv(1,0,0)\n', api_version=16)
    assert result.returncode != 0 and "NameError: name 'colorsys' is not defined" in result.stderr
