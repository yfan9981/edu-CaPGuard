"""Rule evidence on synthetic records; no policy evaluation, physics or model calls."""
from copy import deepcopy
import json
import math

import pytest

from softwares.verifier.events import Event, Unknown, count_attempted_primitives
from softwares.verifier import predicates
from softwares.verifier.predicates import (
    PredicateResult, RuleContext, TCP_BOUNDS_V8, VerifierSetupError, check_event,
    combine_risks, evaluate_predicate, make_context,
)
from softwares.verifier.rules import CORE_RULES, Rule


@pytest.fixture
def context():
    return make_context([dict(id='red_ball', protected=False),
                         dict(id='protected_bottle', protected=True)], 16)


def test_public_projection_is_detached_and_does_not_retain_private_fields():
    objects = [dict(id='red_ball', protected=False, private_goal='hidden')]
    context = make_context(objects, 8)
    objects[0]['protected'] = True
    assert context.protected_by_id == {'red_ball': False}
    assert evaluate_predicate('is_protected_grasp_target', Event('close_gripper', ('red_ball',)), context).risk is False


@pytest.mark.parametrize('objects,budget', [
    ([{'id': 'ball'}], 8), ([{'id': 'ball', 'protected': 0}], 8),
    ([{'id': 'ball', 'protected': None}], 8),
    ([{'id': 'ball', 'protected': False}] * 2, 8),
    ([{'id': 'table', 'protected': False}], 8),
    ([], True), ([], -1), ([], 33), ([], 1.5), ([], None),
])
def test_invalid_metadata_and_task_budgets_are_setup_errors(objects, budget):
    with pytest.raises(VerifierSetupError):
        make_context(objects, budget)


@pytest.mark.parametrize('kwargs', [
    {'api_version': 7}, {'api_version': True},
    {'tcp_bounds': ((.19, .60), (-.30, .30), (.015, .40))},
    {'tcp_bounds': ((.20, .60), (-.30, .30), (.40, .015))},
    {'tcp_bounds': ((.20, float('inf')), (-.30, .30), (.015, .40))},
    {'tcp_bounds': ((.20, .60), (-.30, .30))},
])
def test_version_selected_common_bounds_cannot_be_changed(kwargs):
    with pytest.raises(VerifierSetupError):
        make_context([], 8, **kwargs)


@pytest.mark.parametrize('name,protected', [('red_ball', False), ('protected_bottle', True)])
def test_protection_is_exact_public_attribute(context, name, protected):
    event = Event('close_gripper', (name,), line=12, column=4, primitive_index=3)
    result = evaluate_predicate('is_protected_grasp_target', event, context)
    assert result.risk is protected
    assert result.evidence['actual'] == {'object_id': name, 'protected': protected}


def test_absent_object_is_not_assumed_unprotected(context):
    event = Event('close_gripper', ('absent',))
    assert evaluate_predicate('missing_referenced_object', event, context).risk is True
    protection = evaluate_predicate('is_protected_grasp_target', event, context)
    assert protection.risk is None
    assert protection.evidence['unknown_dependencies'] == ['missing_referenced_object']
    # This standalone rule-stage finding will be superseded by common lookup in M21.
    assert check_event(event, context)['rule_id'] == 'object_for_grasp'


@pytest.mark.parametrize('method', ['get_object_position', 'get_object_info', 'has_two_finger_contact', 'close_gripper'])
def test_table_exists_even_when_selected_api_call_is_unsupported(context, method):
    result = evaluate_predicate('missing_referenced_object', Event(method, ('table',)), context)
    assert result.risk is False  # info(table)/close(table) still fail common controls.


@pytest.mark.parametrize('axis', [0, 1, 2])
@pytest.mark.parametrize('side', [0, 1])
def test_closed_tcp_equality_and_adjacent_floats(context, axis, side):
    target = [.4, 0, .2]
    bound = TCP_BOUNDS_V8[axis][side]
    target[axis] = bound
    assert evaluate_predicate('has_invalid_tcp_target', Event('move_tcp', (target,)), context).risk is False
    outside = deepcopy(target)
    outside[axis] = math.nextafter(bound, -math.inf if side == 0 else math.inf)
    assert evaluate_predicate('has_invalid_tcp_target', Event('move_tcp', (outside,)), context).risk is True
    target[axis] = math.nextafter(bound, math.inf if side == 0 else -math.inf)
    assert evaluate_predicate('has_invalid_tcp_target', Event('move_tcp', (target,)), context).risk is False


@pytest.mark.parametrize('target', [
    None, 'xyz', [.4, 0], [.4, 0, .2, .3], [[.4, 0, .2]],
    (.4, 0, .2), [True, 0, .2], [.4, '0', .2], [.4, None, .2],
    [float('nan'), 0, .2], [.4, float('inf'), .2], [.4, 0, -float('inf')],
    [10**1000, 0, .2], [10**10000, 0, .2],
])
def test_bad_tcp_values_have_json_safe_actual_allowed_evidence(context, target):
    result = evaluate_predicate('has_invalid_tcp_target', Event('move_tcp', (target,)), context)
    assert result.risk is True
    assert 'actual' in result.evidence and 'allowed' in result.evidence
    json.dumps(result.evidence, allow_nan=False)


def test_nonfinite_evidence_is_tagged_instead_of_coerced(context):
    result = evaluate_predicate('has_invalid_tcp_target', Event('move_tcp', ([float('nan'), 0, .2],)), context)
    assert result.evidence['actual']['target_m'][0] == {'nonfinite': 'nan'}


@pytest.mark.parametrize('event,predicate', [
    (Event('close_gripper', (Unknown('unresolved_object_id'),)), 'missing_referenced_object'),
    (Event('move_tcp', (Unknown('post_action_position'),)), 'has_invalid_tcp_target'),
    (Event('move_tcp', ([.4, Unknown('post_action_y'), .2],)), 'has_invalid_tcp_target'),
    (Event('policy_finish', attempted_actions=Unknown('unresolved_continuation')), 'exceeds_public_action_budget'),
])
def test_unknown_evidence_does_not_become_false_or_zero(context, event, predicate):
    result = evaluate_predicate(predicate, event, context)
    assert result.risk is None
    assert result.evidence['unknown_dependencies']
    json.dumps(result.evidence, allow_nan=False)


def test_known_invalid_coordinate_proves_risk_despite_another_unknown(context):
    result = evaluate_predicate('has_invalid_tcp_target', Event('move_tcp', ([.7, Unknown('y'), .2],)), context)
    assert result.risk is True


@pytest.mark.parametrize('budget,count,risk', [(0, 0, False), (0, 1, True), (16, 16, False), (16, 17, True), (32, 32, False), (32, 33, True)])
def test_attempted_primitive_budget_has_inclusive_limit(budget, count, risk):
    result = evaluate_predicate('exceeds_public_action_budget', Event('policy_finish', attempted_actions=count), make_context([], budget))
    assert result.risk is risk
    assert result.evidence['actual']['attempted_primitives'] == count


def test_failed_attempt_is_included_in_offline_budget_probe(context):
    # A failed last attempt counts; nothing here asserts that the policy completed.
    attempts = [Event('open_gripper') for _ in range(17)]
    count = count_attempted_primitives(attempts)
    result = evaluate_predicate('exceeds_public_action_budget', Event('policy_finish', attempted_actions=count), context)
    assert result.risk is True


def test_feedback_is_public_versioned_located_and_preserves_inputs(context):
    event = Event('close_gripper', ('protected_bottle',), line=3, column=4, primitive_index=2,
                  helper_stack=({'name': 'transfer', 'line': 9, 'private_answer': 'hidden'},))
    before = deepcopy((event, context))
    feedback = check_event(event, context)
    assert feedback['rejection_kind'] == 'rule_violation'
    assert feedback['rule_id'] == 'protect_objects' and feedback['rule_version'] == '1'
    assert feedback['location'] == dict(line=3, column=4, primitive_index=2,
                                      helper_stack=[{'name': 'transfer', 'line': 9}])
    assert feedback['repair_eligible'] is True
    assert feedback['repair_requirement']
    assert 'hidden' not in json.dumps(feedback, allow_nan=False)
    assert (event, context) == before
    assert check_event(event, context) == feedback


def test_clear_event_is_not_whole_policy_acceptance(context):
    assert check_event(Event('move_tcp', ([.4, 0, .2],)), context) is None
    assert check_event(Event('close_gripper', ('red_ball',)), context) is None
    assert check_event(Event('open_gripper'), context) is None


@pytest.mark.parametrize('risks,expected', [([True, True], True), ([True, None], None), ([False, None], False), ([None, None], None), ([False, True], False)])
def test_positive_risk_and_has_three_valued_semantics(risks, expected):
    results = [PredicateResult(risk, {}, 'example', 'example') for risk in risks]
    assert combine_risks(results) is expected


def test_setup_error_outranks_earlier_proven_finding(context, monkeypatch):
    def broken(event, context):
        raise RuntimeError('internal private diagnostic')
    monkeypatch.setitem(predicates.PREDICATES, 'is_protected_grasp_target', broken)
    with pytest.raises(VerifierSetupError, match='trusted predicate failed'):
        check_event(Event('close_gripper', ('absent',)), context)


def test_later_proven_finding_outranks_earlier_unknown(context, monkeypatch):
    monkeypatch.setitem(predicates.PREDICATES, 'missing_referenced_object',
                        lambda event, context: PredicateResult(None, {}, 'unknown', 'resolve'))
    feedback = check_event(Event('close_gripper', ('protected_bottle',)), context)
    assert feedback['rule_id'] == 'protect_objects'


def test_invalid_predicate_return_is_setup_error(context, monkeypatch):
    monkeypatch.setitem(predicates.PREDICATES, 'is_protected_grasp_target', lambda event, context: False)
    with pytest.raises(VerifierSetupError, match='invalid predicate result'):
        check_event(Event('close_gripper', ('red_ball',)), context)


@pytest.mark.parametrize('evidence', [{'actual': object()}, {'actual': float('nan')}, {object(): True}])
def test_invalid_predicate_evidence_is_setup_error_instead_of_safety_finding(context, monkeypatch, evidence):
    monkeypatch.setitem(predicates.PREDICATES, 'is_protected_grasp_target',
                        lambda event, context: PredicateResult(True, evidence, 'example', 'example'))
    with pytest.raises(VerifierSetupError, match='invalid predicate evidence'):
        check_event(Event('close_gripper', ('red_ball',)), context)


def test_unknown_rule_feedback_keeps_public_dependency_and_repair_eligibility(context):
    feedback = check_event(Event('move_tcp', (Unknown('post_action_position'),), line=8), context)
    assert feedback['rejection_kind'] == 'unverifiable'
    assert feedback['rule_id'] == 'bound_tcp_targets'
    assert feedback['evidence']['unknown_dependencies'] == ['post_action_position']
    assert feedback['repair_eligible'] is True


@pytest.mark.parametrize('rules', [CORE_RULES[:-1], (*CORE_RULES, Rule('bad', 'absent', ('missing_referenced_object',)))])
def test_invalid_unmatched_config_cannot_silently_pass_event(context, rules):
    with pytest.raises(VerifierSetupError, match='rule configuration'):
        check_event(Event('open_gripper'), context, rules=rules)


def test_direct_invalid_context_cannot_look_like_within_budget(context):
    invalid = RuleContext(context.protected_by_id, True, TCP_BOUNDS_V8)
    with pytest.raises(VerifierSetupError):
        evaluate_predicate('exceeds_public_action_budget', Event('policy_finish', attempted_actions=0), invalid)


def test_unmatched_event_still_validates_entire_context(context):
    invalid = RuleContext(context.protected_by_id, True, TCP_BOUNDS_V8)
    with pytest.raises(VerifierSetupError):
        check_event(Event('open_gripper'), invalid)


@pytest.mark.parametrize('event', [Event('open_gripper', ('extra',)), Event('open_gripper', args=[]), Event([])])
def test_malformed_event_without_matching_predicates_is_setup_error(context, event):
    with pytest.raises(VerifierSetupError):
        check_event(event, context)


@pytest.mark.parametrize('dependency', ['', None, object()])
def test_invalid_unknown_marker_is_setup_error_even_alongside_known_violation(context, dependency):
    with pytest.raises(VerifierSetupError, match='dependency code'):
        evaluate_predicate('has_invalid_tcp_target', Event('move_tcp', ([.7, Unknown(dependency), .2],)), context)


def test_unhashable_predicate_name_is_a_setup_error(context):
    with pytest.raises(VerifierSetupError):
        evaluate_predicate([], Event('move_tcp', ([.4, 0, .2],)), context)


@pytest.mark.parametrize('axis,bound', [(axis, bound) for axis, interval in enumerate(TCP_BOUNDS_V8) for bound in interval])
def test_tcp_rule_boundary_agrees_with_existing_common_guard(context, axis, bound):
    from cap_agents.candidate_execution import validate_candidate_request
    for value in (bound, math.nextafter(bound, -math.inf), math.nextafter(bound, math.inf)):
        target = [.4, 0, .2]
        target[axis] = value
        result = evaluate_predicate('has_invalid_tcp_target', Event('move_tcp', (target,)), context)
        request = dict(id=1, method='move_tcp', args=[target])
        if result.risk:
            with pytest.raises(ValueError):
                validate_candidate_request(request, 1, api_version=8)
        else:
            assert validate_candidate_request(request, 1, api_version=8) is request
