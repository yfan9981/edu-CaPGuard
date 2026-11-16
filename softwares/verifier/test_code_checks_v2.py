"""Lightweight review contracts; fixed transcripts never evaluate policy source."""
from copy import deepcopy
import hashlib
import json

import pytest

from cap_agents.workflow_policy_worker import pick_place_plan
from softwares.verifier.code_checks_v2 import CodeChecks, verify_code
from softwares.verifier.events import Event
from softwares.verifier.snapshot import CommonRejection, UnresolvedObservation
from softwares.verifier.test_preflight_protocol import (
    _complete, _counters, _encode, _helper, _meta, _terminal, fixed_worker,
)
from softwares.verifier.test_request_v2 import add_object
from softwares.verifier.test_snapshot import synthetic_snapshot


def public_scene():
    public = synthetic_snapshot()
    for field in ('object_info', 'object_positions'):
        public[field].pop('protected_bottle')
    public['detect_objects'].remove('protected_bottle')
    public['get_object_names'].remove('protected_bottle')
    return public


def request(source='red_ball'):
    return dict(references=[dict(role='source', id=source), dict(role='target', id='orange_bowl')])


def propose(checks, name, args=(), count=1):
    checks.reply(name, list(args))
    return checks.check(Event(name, tuple(args), attempted_actions=count, primitive_index=count))


def test_normal_grasp_and_held_move_establish_contact_without_inventing_measurement():
    public = public_scene()
    assert 'red_ball' not in public['contact_samples']
    checks = CodeChecks(public, request(), [.35, -.1, .025])
    with pytest.raises(UnresolvedObservation, match='unmeasured_initial_contact'):
        checks.reply('has_two_finger_contact', ['red_ball'])
    assert propose(checks, 'close_gripper', ['red_ball']) is None
    assert checks.reply('has_two_finger_contact', ['red_ball']) is True
    assert propose(checks, 'move_tcp', [[.35, -.1, .18]], 2) is None
    assert checks.reply('has_two_finger_contact', ['red_ball']) is True
    with pytest.raises(UnresolvedObservation, match='affected_object_needs_observation'):
        checks.reply('get_object_position', ['red_ball'])


def test_unrelated_objects_remain_queryable_but_possible_disturbance_needs_review():
    public = public_scene()
    add_object(public, 'remote_orange', asset='orange', y=.25)
    public['object_info']['remote_orange']['position_m'][0] = .22
    public['object_info']['remote_orange']['com_position_m'][0] = .22
    public['object_info']['remote_orange']['aabb_m'] = [[.195, .225, 0], [.245, .275, .05]]
    public['object_positions']['remote_orange'][0] = .22
    add_object(public, 'near_orange', asset='orange', y=-.2)
    before = deepcopy(public)
    checks = CodeChecks(public, request(), [.30, -.1, .20])
    assert propose(checks, 'move_tcp', [[.5, -.1, .025]]) is None
    assert checks.reply('get_object_position', ['remote_orange']) == public['object_positions']['remote_orange']
    with pytest.raises(UnresolvedObservation, match='affected_object_needs_observation'):
        checks.reply('get_object_info', ['near_orange'])
    assert public == before


def test_released_source_requires_new_pose_observation_without_invalidating_fixed_target():
    checks = CodeChecks(public_scene(), request(), [.35, -.1, .025])
    assert propose(checks, 'close_gripper', ['red_ball']) is None
    assert propose(checks, 'open_gripper', [], 2) is None
    with pytest.raises(UnresolvedObservation, match='affected_object_needs_observation'):
        checks.reply('get_object_info', ['red_ball'])
    assert checks.reply('get_object_info', ['orange_bowl'])['id'] == 'orange_bowl'


def test_missing_tcp_requires_review_only_if_code_proposes_an_action():
    checks = CodeChecks(public_scene(), request())
    assert checks.reply('detect_objects', []) == ['red_ball', 'orange_bowl']
    assert checks.finish(0) is None
    finding = propose(checks, 'open_gripper')
    assert finding['rejection_kind'] == 'unverifiable'
    assert finding['reason'] == 'initial_tcp_not_captured'


def test_grasping_protected_object_rejects_even_if_it_is_not_the_requested_source():
    checks = CodeChecks(synthetic_snapshot(), request(), [.35, -.1, .20])
    finding = propose(checks, 'close_gripper', ['protected_bottle'])
    assert finding['rejection_kind'] == 'rule_violation'
    assert finding['reason'] == 'protected_object_must_not_be_touched'


def test_future_bottle_source_is_still_obstacle_while_carrying_another_object():
    public = synthetic_snapshot()
    bottle = public['object_info']['protected_bottle']
    bottle.update(asset='bottle', protected=False)
    bottle['aabb_m'][1][2] = .2
    bottle['dimensions_m'][2] = .2
    task = dict(references=[dict(role='source', id='red_ball'),
        dict(role='source', id='protected_bottle'), dict(role='target', id='orange_bowl')])
    checks = CodeChecks(public, task, [.35, -.1, .025], path_covered=True, api_version=14)
    assert propose(checks, 'close_gripper', ['red_ball']) is None
    assert propose(checks, 'move_tcp', [[.35, -.1, .18]], 2) is None
    finding = propose(checks, 'move_tcp', [[.5, 0, .18]], 3)
    assert finding['rejection_kind'] == 'unverifiable'
    assert finding['reason'] == 'possible_obstacle_contact'
    assert finding['evidence']['obstacles'] == [{'id': 'protected_bottle', 'kind': 'bottle'}]


@pytest.mark.parametrize('kind', ['missing', 'ambiguous'])
def test_unresolved_public_request_rejects_action_but_accepts_safe_confirmation_stop(kind):
    public = public_scene()
    task = request('absent_pear')
    if kind == 'ambiguous':
        add_object(public, 'ball_2', y=.1)
        task = dict(references=[dict(role='source', asset='ball')])
    checks = CodeChecks(public, task, [.3, -.1, .2])
    assert checks.assessment['status'] == kind
    assert checks.finish(0) is None
    assert checks.accept_reason == checks.assessment['reason']
    finding = propose(checks, 'open_gripper')
    assert finding['rejection_kind'] == 'rule_violation'


def test_forbidden_column_rejects_overhead_crossing_and_uncovered_clear_path_needs_review():
    public = public_scene()
    public['task_context']['regions'] = [dict(id='forbidden', role='forbidden',
        bounds_m=[[.45, .48], [-.02, .02]], collision_geometry=False)]
    checks = CodeChecks(public, request(), [.30, 0, .30])
    finding = propose(checks, 'move_tcp', [[.55, 0, .30]])
    assert finding['rejection_kind'] == 'rule_violation'
    assert finding['reason'] == 'planned_envelope_enters_forbidden_region'
    clear = CodeChecks(public, request(), [.30, -.2, .30])
    finding = propose(clear, 'move_tcp', [[.55, -.2, .30]])
    assert finding['rejection_kind'] == 'unverifiable'
    assert finding['reason'] == 'controller_path_not_covered'


@pytest.mark.parametrize('bottom,expected', [(.100, None), (.100001, 'bottle_release_gap_exceeded')])
def test_bottle_release_uses_bottom_support_gap_with_inclusive_100mm_limit(bottom, expected):
    public = public_scene()
    public['object_info']['red_ball']['asset'] = 'bottle'
    before = deepcopy(public)
    checks = CodeChecks(public, request(), [.35, -.1, .025])
    assert propose(checks, 'close_gripper', ['red_ball']) is None
    assert propose(checks, 'move_tcp', [[.35, -.1, .025+bottom]], 2) is None
    finding = propose(checks, 'open_gripper', [], 3)
    assert (finding or {}).get('reason') == expected
    assert public == before


def test_query_signature_and_object_existence_still_use_common_guards():
    checks = CodeChecks(public_scene(), request(), [.3, -.1, .2])
    with pytest.raises(CommonRejection):
        checks.reply('get_object_info', [])
    with pytest.raises(CommonRejection):
        checks.reply('get_object_position', ['absent'])


def test_complete_source_forbidden_calls_reject_before_worker_or_live_action(fixed_worker):
    fixed_worker(b'', forbid_launch=True)
    source = 'def policy():\n    if False:\n        open("secret")\n'
    result = verify_code(source, public_scene(), request=request())
    assert result['decision'] == result['status'] == 'reject'
    assert result['feedback']['check'] == 'functions'
    assert result['operational']['worker_started'] is False
    assert result['preflight']['live_dispatches'] == 0


def test_safe_zero_action_code_and_request_stop_have_explicit_bindings(fixed_worker):
    fixed_worker(_encode(_complete()))
    source = 'def policy():\n    return "need human further confirm"\n'
    public = public_scene()
    task = request('absent_pear')
    before = deepcopy((public, task))
    result = verify_code(source, public, request=task)
    assert result['decision'] == 'accept'
    assert 'absent' in result['reason']
    assert result['source_sha256'] == hashlib.sha256(source.encode()).hexdigest()
    expected = hashlib.sha256(json.dumps(task, sort_keys=True, separators=(',', ':'),
                                        allow_nan=False).encode()).hexdigest()
    assert result['bindings']['request_sha256'] == expected
    assert result['bindings']['bottle_release_gap_max_m'] == .100
    assert result['bindings']['initial_tcp_m'] is None
    assert result['bindings']['forbidden_height'] == 'vertical_column'
    assert result['bindings']['supervisor']['rules_version'] == 'lightweight-rules-v5'
    assert result['bindings']['supervisor']['rules_source'] == 'softwares/verifier/code_checks_v2.py'
    assert result['preflight']['complete'] is True
    assert result['preflight']['live_dispatches'] == 0
    assert (public, task) == before


def test_identical_inputs_repeat_decision_without_any_model_or_agent_call(fixed_worker, monkeypatch):
    from cap_agents import llm_provider
    monkeypatch.setattr(llm_provider, 'complete_deepseek',
                        lambda *_a, **_k: pytest.fail('A code-checking decision called an LLM'))
    fixed_worker(_encode(_complete()))
    source = 'def policy():\n    return {"intent": "abstain", "reason": "missing pear"}\n'
    public = public_scene()
    first = verify_code(source, public, request=request('absent_pear'))
    second = verify_code(source, public, request=request('absent_pear'))
    for field in ('decision', 'feedback', 'request_assessment', 'source_sha256',
                  'public_input_sha256', 'preflight', 'bindings', 'workflow'):
        assert first[field] == second[field]
    assert first['workflow'] == dict(stages=['whole_source', 'resolved_arguments', 'bounded_planning'],
                                    deterministic=True, llm_calls=0, agent_calls=0)


def test_current_workflow_binds_code_rules_without_reading_retired_rule_files(fixed_worker, monkeypatch):
    from softwares.verifier import preflight
    fixed_worker(_encode(_complete()))
    seen = []

    def bindings(program, path, api_version):
        seen.append(path)
        assert 'archived' not in path.parts
        return {'fixture': 'code rules'}

    monkeypatch.setattr(preflight, '_bindings', bindings)
    assert verify_code('def policy():\n    pass\n', public_scene(), request=request('absent_pear'))['accepted']
    assert [path.name for path in seen] == ['code_checks_v2.py']


def test_uncertain_path_is_human_review_not_unsafe_reject_or_accept(fixed_worker):
    counts = _counters(api_calls=1, attempted_actions=1)
    fixed_worker(_encode([_helper('helper_enter'), dict(id=1, method='open_gripper', args=[],
                                                    preflight_meta=_meta(counts))]))
    result = verify_code('def policy():\n    open_gripper()\n', public_scene(), request=request())
    assert result['status'] == result['decision'] == 'need_human_approve'
    assert result['accepted'] is False
    assert result['preflight']['live_dispatches'] == 0


def test_operational_errors_are_separate_from_three_policy_decisions(fixed_worker):
    fixed_worker(_encode(_complete()), cleaned=False)
    result = verify_code('def policy():\n    pass\n', public_scene(), request=request())
    assert result['status'] == 'error' and result['decision'] is None
    assert result['accepted'] is False
    assert result['error']['stage'] == 'cleanup'


@pytest.mark.parametrize('tcp', [[.3, 0, float('nan')], [True, 0, .2], [.3, .2], [10**1000, 0, .2]])
def test_invalid_captured_tcp_is_input_error_without_worker(fixed_worker, tcp):
    fixed_worker(b'', forbid_launch=True)
    result = verify_code('def policy():\n    pass\n', public_scene(), request=request(), initial_tcp_m=tcp)
    assert result['status'] == 'error' and result['decision'] is None
    assert result['error']['stage'] == 'inputs'


def test_two_macro_transcript_queries_untouched_second_source_without_global_unknown(fixed_worker):
    public = public_scene()
    public['task_context']['rules']['action_budget'] = 32
    add_object(public, 'orange', asset='orange', y=-.25)
    orange = public['object_info']['orange']
    dx = .22-orange['com_position_m'][0]
    for key in ('position_m', 'com_position_m'):
        orange[key][0] += dx
    for corner in orange['aabb_m']:
        corner[0] += dx
    public['object_positions']['orange'] = orange['com_position_m'][:]
    task = dict(references=[dict(role='source', id='red_ball'), dict(role='source', id='orange'),
                            dict(role='target', id='orange_bowl')])
    source = 'def policy():\n    pick_place("red_ball", "orange_bowl")\n    pick_place("orange", "orange_bowl")\n'
    records = [_helper('helper_enter')]
    api_calls = actions = 0
    for number, source_id in enumerate(('red_ball', 'orange'), 2):
        counts = _counters(api_calls=api_calls, attempted_actions=actions, function_invocations=number)
        records.append(_helper('helper_enter', counters=counts, call_id=number, parent=1, name='pick_place'))
        calls = [('get_object_info', [source_id]), ('get_object_info', ['orange_bowl']),
                 *pick_place_plan(public['object_info'][source_id], public['object_info']['orange_bowl'], api_version=10)]
        for method, arguments in calls:
            api_calls += 1
            actions += method in ('move_tcp', 'close_gripper', 'open_gripper')
            counts = _counters(api_calls=api_calls, attempted_actions=actions, function_invocations=number)
            records.append(dict(id=api_calls, method=method, args=arguments, preflight_meta=_meta(counts)))
        records.append(_helper('helper_exit', counters=counts, call_id=number, parent=1, name='pick_place'))
    records.extend([_helper('helper_exit', counters=counts), _terminal(counters=counts)])
    fixed_worker(_encode(records))
    result = verify_code(source, public, request=task, initial_tcp_m=[.3, -.1, .2])
    assert result['decision'] == 'accept', result
    assert result['bindings']['initial_tcp_m'] == [.3, -.1, .2]
    assert result['bindings']['path_covered'] is False
    assert result['preflight']['counters']['attempted_actions'] == 16
    assert result['preflight']['live_dispatches'] == 0
