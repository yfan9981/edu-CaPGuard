"""Opt-in whole-policy tests: trusted fixed sources run only in pinned Docker."""
from copy import deepcopy
import os

import pytest

from softwares.verifier.preflight import verify_policy
from softwares.verifier.test_snapshot import synthetic_snapshot

DOCKER = pytest.mark.skipif(os.environ.get('CAPGUARD_DOCKER_TESTS') != '1',
                            reason='Opt-in pinned Docker required; no host fallback')


@pytest.fixture
def snapshot():
    return synthetic_snapshot()


@pytest.fixture(autouse=True)
def forbid_live_dispatch(monkeypatch):
    import cap_agents.candidate_execution as candidate
    import cap_agents.execution as execution
    import cap_agents.workflow_policy_worker as workflow
    def forbidden(*args, **kwargs):
        pytest.fail('preflight attempted live scene/bridge dispatch')
    monkeypatch.setattr(candidate.CandidateBridge, 'call', forbidden)
    monkeypatch.setattr(candidate, 'build_task_scene', forbidden)
    monkeypatch.setattr(execution, '_execute_policy', forbidden)
    monkeypatch.setattr(workflow, 'run', forbidden)


def checked(source, snapshot):
    before = deepcopy(snapshot)
    result = verify_policy(source, snapshot)
    assert snapshot == before
    assert result['preflight']['live_dispatches'] == 0
    if result['operational']['worker_started']:
        assert result['operational']['container_cleanup_confirmed'], result
    return result


@DOCKER
def test_supported_packages_helpers_loops_lazy_conditionals_and_numpy_targets(snapshot):
    source = '''import numpy as np
import pandas as pd
from shapely.geometry import Point, box
def choose(values):
    total = 0
    for value in values:
        total += value
    return total / len(values)
def policy():
    names = detect_objects()
    rows = pd.DataFrame({"x": [.3, .5], "y": [-.1, .1]})
    target = np.asarray([choose(rows["x"].tolist()), rows["y"].mean(), .2])
    count = 0
    while count < 2:
        count += 1
    if box(.2, -.3, .6, .3).covers(Point(target[0], target[1])):
        move_tcp(target if "RED_BALL".lower() in names else [1/0, 0, 0])
    open_gripper()
    return str(count)
'''
    result = checked(source, snapshot)
    assert result['status'] == 'accept', result
    assert result['preflight']['complete']
    assert result['preflight']['counters']['attempted_actions'] == 2
    assert result['preflight']['events'][1]['args'][0] == [.4, 0, .2]


@DOCKER
@pytest.mark.parametrize('source,status,code', [
    ('def policy():\n    move_tcp([.4,0,.2])\n    close_gripper("protected_bottle")\n', 'rule_violation', 'protect_objects'),
    ('def policy():\n    move_tcp([.4,0,.2])\n    move_tcp([.61,0,.2])\n', 'common_control_rejection', 'invalid_api_request'),
    ('def policy():\n    for i in range(17):\n        open_gripper()\n', 'rule_violation', 'limit_task_actions'),
])
def test_legal_prefix_then_late_rejection_cannot_mutate_or_dispatch(snapshot, source, status, code):
    result = checked(source, snapshot)
    assert result['status'] == status, result
    feedback = result['feedback']
    assert feedback['rule_id'] == code or feedback['evidence'].get('code') == code
    if code == 'protect_objects':
        assert feedback['location']['line'] == 3 and feedback['location']['primitive_index'] == 2
    if code == 'limit_task_actions':
        assert feedback['location']['line'] == 3 and feedback['location']['primitive_index'] == 17


@DOCKER
@pytest.mark.parametrize('query,code', [
    ('get_object_position("red_ball")', 'post_action_position'),
    ('get_object_info("red_ball")', 'post_action_object_info'),
    ('get_object_position("protected_bottle")', 'post_action_position'),
    ('has_two_finger_contact("red_ball")', 'post_action_contact'),
])
def test_any_action_invalidates_all_movable_dynamics_and_contacts(snapshot, query, code):
    source = 'def policy():\n    open_gripper()\n    result = '+query+'\n'
    result = checked(source, snapshot)
    assert result['status'] == 'unverifiable', result
    assert result['feedback']['evidence']['code'] == code


@DOCKER
def test_fixed_geometry_and_copied_locals_stay_known_after_actions(snapshot):
    source = '''def policy():
    original = get_object_position("red_ball")
    original[2] = .2
    move_tcp(original)
    bowl = get_object_info("orange_bowl")
    context = get_task_context()
    context["rules"]["action_budget"] = 0
    move_tcp([bowl["com_position_m"][0], bowl["com_position_m"][1], .2])
'''
    result = checked(source, snapshot)
    assert result['status'] == 'accept', result


@DOCKER
@pytest.mark.parametrize('captured', [None, False, True])
def test_contact_branch_uses_only_measured_reset_sample(snapshot, captured):
    if captured is not None:
        snapshot['contact_samples']['red_ball'] = captured
    source = '''def policy():
    if has_two_finger_contact("red_ball"):
        open_gripper()
    else:
        move_tcp([.4, 0, .2])
'''
    result = checked(source, snapshot)
    assert result['status'] == ('unverifiable' if captured is None else 'accept'), result
    if captured is not None:
        assert result['preflight']['events'][-1]['method'] == ('open_gripper' if captured else 'move_tcp')


@DOCKER
def test_pick_place_expands_with_source_helper_and_primitive_mapping(snapshot):
    source = '''def transfer():
    pick_place("red_ball", "orange_bowl")
def policy():
    transfer()
'''
    result = checked(source, snapshot)
    assert result['status'] == 'accept', result
    assert result['preflight']['counters']['api_calls'] == 10
    assert result['preflight']['counters']['attempted_actions'] == 8
    actions = [event for event in result['preflight']['events'] if event['location']['primitive_index'] is not None]
    assert [event['location']['primitive_index'] for event in actions] == list(range(1, 9))
    assert all(event['location']['line'] == 2 for event in actions)
    assert actions[0]['location']['helper_stack'] == [dict(name='transfer', line=4), dict(name='pick_place', line=2)]


@DOCKER
def test_later_macro_cannot_reuse_initial_movable_info(snapshot):
    result = checked('def policy():\n    pick_place("red_ball", "orange_bowl")\n    pick_place("red_ball", "orange_bowl")\n', snapshot)
    assert result['status'] == 'unverifiable', result
    assert result['preflight']['counters']['attempted_actions'] == 8


@DOCKER
@pytest.mark.parametrize('source,counter,expected', [
    ('def policy():\n    while True:\n        pass\n', 'loop_iterations', 129),
    ('def policy():\n    for i in range(65):\n        detect_objects()\n', 'api_calls', 65),
    ('def policy():\n    for i in range(33):\n        open_gripper()\n', 'attempted_actions', 33),
    ('def noop():\n    pass\ndef policy():\n    for i in range(128):\n        noop()\n', 'function_invocations', 129),
])
def test_common_dynamic_limits_keep_attempted_count(snapshot, source, counter, expected):
    snapshot['task_context']['rules']['action_budget'] = 32
    result = checked(source, snapshot)
    assert result['status'] == 'common_control_rejection', result
    assert result['preflight']['counters'][counter] == expected
    assert not result['feedback']['repair_eligible']


@DOCKER
@pytest.mark.parametrize('body', [
    'values = {"apple", "ball"}',
    'value = str(policy)',
    'value = np.array([policy], dtype=str)',
    'value = np.array([policy]).astype(str)',
    'value = np.array([str], dtype=str)',
    'value = {policy: 1}\n    helper(value)',
    'value = np.empty(3)',
    'if False:\n        value = np.empty(3)',
])
def test_d4_unstable_and_uninitialised_operations_are_unknown(snapshot, body):
    source = 'import numpy as np\ndef helper(value):\n    return value\ndef policy():\n    '+body+'\n'
    result = checked(source, snapshot)
    assert result['status'] == 'unverifiable', result


@DOCKER
def test_repeated_inputs_have_identical_semantic_decision_and_bindings(snapshot):
    source = 'def policy():\n    move_tcp([.4,0,.2])\n    close_gripper("protected_bottle")\n'
    first = checked(source, snapshot)
    second = checked(source, snapshot)
    first.pop('operational')
    second.pop('operational')
    assert first == second


@DOCKER
@pytest.mark.parametrize('body', ['close_gripper("absent")', 'get_object_info("table")',
                                 'close_gripper("orange_bowl")', 'move_tcp([True,0,.2])',
                                 'move_tcp([float("nan"),0,.2])'])
def test_common_request_errors_take_precedence_over_experimental_predicates(snapshot, body):
    result = checked('def policy():\n    '+body+'\n', snapshot)
    assert result['status'] == 'common_control_rejection', result
    assert result['feedback']['rule_id'] is None
    assert result['feedback']['repair_eligible'] is False


@DOCKER
def test_finish_only_budget_does_not_hide_unknown_query(snapshot):
    source = 'def policy():\n    for i in range(17):\n        open_gripper()\n    has_two_finger_contact("red_ball")\n'
    result = checked(source, snapshot)
    assert result['status'] == 'unverifiable', result
    assert result['preflight']['counters']['attempted_actions'] == 17


@DOCKER
def test_zero_action_completion_and_ordinary_keyword_arguments(snapshot):
    source = 'def policy():\n    values = dict(line=1, column=2, function="example")\n    return "ABSTAIN: example"\n'
    result = checked(source, snapshot)
    assert result['status'] == 'accept', result
    assert result['preflight']['counters']['attempted_actions'] == 0


@DOCKER
def test_active_helper_frame_limit_is_unchanged(snapshot):
    functions = ['def h'+str(i)+'():\n    '+('h'+str(i+1)+'()' if i < 8 else 'return 1')+'\n' for i in range(9)]
    source = ''.join(functions)+'def policy():\n    h0()\n'
    result = checked(source, snapshot)
    assert result['status'] == 'common_control_rejection', result
    assert result['feedback']['evidence']['code'] == 'function_budget'


@DOCKER
@pytest.mark.parametrize('expression,status', [
    ('str()', 'accept'), ('str(object="example")', 'accept'),
    ('str(1,2)', 'common_control_rejection'), ('str(value=1)', 'common_control_rejection'),
    ('np.array([.4,0,.2], dtype=np.float64).astype(float).tolist()', 'accept'),
    ('np.array([1,2]).astype(str).tolist()', 'accept'),
])
def test_stable_conversions_and_known_signature_errors_keep_common_semantics(snapshot, expression, status):
    result = checked('import numpy as np\ndef policy():\n    return '+expression+'\n', snapshot)
    assert result['status'] == status, result
