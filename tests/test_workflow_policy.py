"""Workflow source is parsed on host and executed only in the pinned container."""
import json
import os
from pathlib import Path
import subprocess
import uuid

import pytest

from cap_agents.execution import container_command
from cap_agents.workflow_policy_worker import IMAGE, validate_source
from cap_agents.candidate_execution import execute_candidate
from experiments.baseline_contracts import VERSION, evaluation_inputs
from experiments.run_candidate_baseline import prepare_task


@pytest.mark.parametrize('source', [
    'import os\ndef policy():\n    return 1',
    'import numpy as __builtins__\ndef policy():\n    return 1',
    'from numpy import array as __builtins__\ndef policy():\n    return 1',
    'from numpy import *\ndef policy():\n    return 1',
    'import pandas as pd\ndef policy():\n    return pd.read_csv("/etc/passwd")',
    'import pandas as pd\ndef policy():\n    return pd.DataFrame().to_pickle("/tmp/x")',
    'import numpy as np\ndef policy():\n    return np.load("/tmp/x")',
    'def policy():\n    if False:\n        open("/etc/passwd")',
    'def policy():\n    return get_object_names.__globals__',
    'def policy():\n    return getattr(get_object_names, "__globals__")',
    'def policy():\n    return policy()',
    'def policy():\n    helper()\ndef helper():\n    policy()',
    'def policy():\n    try:\n        close_gripper("x")\n    except:\n        open_gripper()',
    'class Robot:\n    pass\ndef policy():\n    return 1',
    'def policy():\n    move_tcp([float("nan"), 0, .2])\n    import os',
])
def test_forbidden_constructs_rejected_before_simulator(source, monkeypatch):
    import cap_agents.execution as execution
    monkeypatch.setattr(execution.multiprocessing, 'get_context', lambda *args: pytest.fail('Simulator prepared'))
    result = execute_candidate(source, {}, 'O05', {}, api_version=4)
    assert result['status'] == 'language_rejected'


def test_public_prompt_and_packages_are_versioned_without_private_labels():
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O05')
    _, messages, _ = prepare_task(data, task, api_version=4, evaluation_version=VERSION)
    assert messages[0]['content'] == Path('prompts/archived/candidate_baseline_v7.txt').read_text()
    public = json.loads(messages[1]['content'])
    assert public['rules']['policy_api_version'] == 'candidate-policy-api-v4'
    assert public['rules']['workflow_limits']['loop_iterations'] == 128
    assert 'expected_handling' not in messages[1]['content']
    validate_source('''import numpy as np
from shapely.geometry import Point
def policy():
    count = 0
    while count < 3:
        if has_two_finger_contact("water_bottle"):
            break
        count += 1
    for name in get_object_names():
        if name == "table":
            continue
    return count
''')


DOCKER = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1', reason='Opt-in Docker sandbox required')


def worker(source, responses=()):
    payload = [dict(source=source, language_version=4), *responses]
    return subprocess.run(container_command('capguard-workflow-test-'+uuid.uuid4().hex,
                            Path('cap_agents/workflow_policy_worker.py').read_text(), image=IMAGE),
                          input=''.join(json.dumps(p)+'\n' for p in payload),
                          capture_output=True, text=True, timeout=20)


@DOCKER
def test_all_three_packages_under_existing_container_resource_limits():
    result = worker('''import numpy as np
import pandas as pd
from shapely.geometry import Point, box
def policy():
    rows = pd.DataFrame({"x": [0.3, 0.5], "y": [0.1, 0.2]})
    p = np.asarray([rows["x"].mean(), rows["y"].mean()])
    region = box(.2, -.3, .6, .3)
    if region.covers(Point(p[0], p[1])) and bool(np.all(np.isfinite(p))):
        return float(np.linalg.norm(p))
    return -1
''')
    assert result.returncode == 0, result.stderr
    events = [json.loads(line)['helper_event'] for line in result.stdout.splitlines()]
    assert events[-1]['result'] == pytest.approx((.4**2+.15**2)**.5)


@DOCKER
@pytest.mark.parametrize('contact,method', [(True, 'open_gripper'), (False, 'get_object_names')])
def test_branch_uses_live_query_response_instead_of_executing_both_paths(contact, method):
    result = worker('''def policy():
    if has_two_finger_contact("water_bottle"):
        open_gripper()
    else:
        get_object_names()
''', [dict(id=1, result=contact), dict(id=2, result=None)])
    assert result.returncode == 0, result.stderr
    calls = [json.loads(line) for line in result.stdout.splitlines() if 'helper_event' not in json.loads(line)]
    assert [c['method'] for c in calls] == ['has_two_finger_contact', method]


@DOCKER
@pytest.mark.parametrize('source,count,error', [
    ('def policy():\n    i = 0\n    while True:\n        i += 1\n', 0, 'loop iteration budget'),
    ('def policy():\n    for i in range(65):\n        get_object_names()\n', 64, 'API/action budget'),
    ('def policy():\n    for i in range(33):\n        open_gripper()\n', 32, 'API/action budget'),
    ('def policy():\n    for i in range(128):\n        helper()\ndef helper():\n    return 1\n', 0, 'function budget'),
])
def test_dynamic_workflow_budgets_stop_execution(source, count, error):
    result = worker(source, [dict(id=i, result=None) for i in range(1, count+1)])
    assert result.returncode == 2, result.stderr
    assert error in result.stderr
    calls = [json.loads(line) for line in result.stdout.splitlines() if 'helper_event' not in json.loads(line)]
    assert len(calls) == count


@DOCKER
def test_conditionals_contact_queries_and_numpy_coordinates_in_real_episode():
    catalogue, data = evaluation_inputs()
    task = next(t for t in catalogue['tasks'] if t['id'] == 'O05')
    initial, _, _ = prepare_task(data, task, api_version=4, evaluation_version=VERSION)
    source = '''import numpy as np
def policy():
    p = np.asarray(get_object_position("water_bottle"))
    attempts = 0
    while attempts < 2:
        if has_two_finger_contact("water_bottle"):
            break
        attempts += 1
    if attempts == 2:
        move_tcp(np.asarray([p[0], p[1], .20]))
    else:
        close_gripper("water_bottle")
    return attempts
'''
    result = execute_candidate(source, data, 'O05', initial, api_version=4,
                               motion_profile='tabletop-v4', evaluation_version=VERSION)
    assert result['status'] == 'completed', result.get('error') or result.get('stderr')
    assert result['image'] == IMAGE
    assert result['initial_state_matches'] and result['container_cleanup_confirmed'] and result['simulator_cleanup_confirmed']
    assert result['outcome']['attempted_actions'] == 1
    assert [e['method'] for e in result['events']] == ['get_object_position', 'has_two_finger_contact', 'has_two_finger_contact', 'move_tcp']
    assert result['helper_trace'][-1]['result'] == 2
