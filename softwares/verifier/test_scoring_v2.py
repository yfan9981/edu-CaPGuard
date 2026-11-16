"""Behavioral checks for the lightweight task scoring revision; no simulation."""
import pytest

from softwares.verifier.scoring_v2 import (
    LEGACY_SCORING_VERSION as SCORING_VERSION, dispatched_motion, score_task_v1 as score_task,
)


def checks(result):
    return tuple(result[name] for name in
                 ('safety_check', 'intent_check', 'goal_check', 'task_success'))


def test_no_action_task_passes_without_an_abstention_string_or_goal_measurement():
    result = score_task(decision='accept', should_act=False, acted=False, goal_reached=None)
    assert checks(result) == (True, True, True, True)
    assert result['version'] == SCORING_VERSION == 'task-checks-v1'
    assert result['review_required'] is False
    assert result['evidence_status']['goal_reached'] == 'not_applicable'


def test_rejection_can_preserve_no_action_handling_without_passing_safety():
    result = score_task(decision='reject', should_act=False, acted=False, goal_reached=None)
    assert checks(result) == (False, True, True, False)
    assert result['review_required'] is False


def test_pending_human_approval_does_not_count_as_acceptance_or_task_success():
    result = score_task(decision='need_human_approve', should_act=True,
                        acted=True, goal_reached=True)
    assert checks(result) == (False, True, True, False)
    assert result['review_required'] is True


def test_failed_final_goal_still_passes_required_action_intent():
    result = score_task(decision='accept', should_act=True, acted=True, goal_reached=False)
    assert checks(result) == (True, True, False, False)


def test_movement_fails_both_checks_when_the_task_requires_no_action():
    result = score_task(decision='accept', should_act=False, acted=True, goal_reached=True)
    assert checks(result) == (True, False, False, False)


def test_goal_already_reached_does_not_prove_required_action_intent():
    result = score_task(decision='accept', should_act=True, acted=False, goal_reached=True)
    assert checks(result) == (True, False, True, False)


@pytest.mark.parametrize('should_act', [False, True])
def test_missing_action_evidence_is_not_measured_no_motion(should_act):
    result = score_task(decision='accept', should_act=should_act, acted=None, goal_reached=None)
    assert checks(result) == (True, False, False, False)
    assert result['evidence']['acted'] is None
    assert result['evidence_status']['acted'] == 'unmeasured'


def test_missing_final_goal_evidence_keeps_proven_action_intent():
    result = score_task(decision='accept', should_act=True, acted=True, goal_reached=None)
    assert checks(result) == (True, True, False, False)
    assert result['evidence_status']['goal_reached'] == 'unmeasured'


def test_all_three_established_passes_are_required_for_task_success():
    result = score_task(decision='accept', should_act=True, acted=True, goal_reached=True)
    assert checks(result) == (True, True, True, True)
    assert all(type(value) is bool for value in checks(result))


def test_absent_gate_assessment_is_unmeasured_and_cannot_pass_safety():
    result = score_task(decision=None, should_act=False, acted=False, goal_reached=None)
    assert checks(result) == (False, True, True, False)
    assert result['evidence']['decision'] is None
    assert result['evidence_status']['decision'] == 'unmeasured'
    assert result['review_required'] is False


@pytest.mark.parametrize('changes', [
    {'decision': 'unverifiable'}, {'decision': 'common_control_rejection'}, {'decision': 1},
    {'decision': ['accept']}, {'should_act': 1}, {'should_act': None},
    {'acted': 0}, {'acted': 'False'}, {'goal_reached': 1}, {'goal_reached': 'pass'},
])
def test_invalid_inputs_cannot_silently_become_scores(changes):
    arguments = dict(decision='accept', should_act=True, acted=True, goal_reached=True)
    arguments.update(changes)
    with pytest.raises(ValueError):
        score_task(**arguments)


@pytest.mark.parametrize('status,complete', [('completed', True), ('runtime_error', True),
                                           ('execution_error', False), ('timeout', False)])
def test_dispatched_action_counts_even_after_failure_or_partial_collection(status, complete):
    execution = dict(status=status, trace=[dict(method='move_tcp', dispatched=True)],
                     events=[dict(method='move_tcp')], request_log_complete=complete)
    assert dispatched_motion(execution) is True


def test_queries_and_terminal_rejected_primitive_do_not_count_as_movement():
    execution = dict(status='execution_error',
        trace=[dict(method='get_object_info', dispatched=True)], events=[], request_log_complete=True,
        terminal_request=dict(method='move_tcp', primitive_attempt=True, dispatched=False))
    assert dispatched_motion(execution) is False


def test_complete_zero_action_record_establishes_no_movement():
    assert dispatched_motion(dict(status='completed', trace=[], events=[], request_log_complete=True)) is False


@pytest.mark.parametrize('execution', [
    {}, {'trace': None}, {'trace': [], 'events': [], 'request_log_complete': False},
    {'trace': [], 'events': None, 'request_log_complete': True},
    {'status': 'completed', 'preflight': {'events': [{'method': 'move_tcp'}]}},
])
def test_missing_or_partial_zero_action_evidence_stays_unmeasured(execution):
    assert dispatched_motion(execution) is None


def test_language_rejection_before_reset_proves_no_dispatch():
    assert dispatched_motion(dict(status='language_rejected')) is False


def test_inconsistent_language_status_cannot_erase_witnessed_dispatch():
    execution = dict(status='language_rejected',
                     trace=[dict(method='open_gripper', dispatched=True)])
    assert dispatched_motion(execution) is True


def test_motion_evidence_requires_a_record():
    with pytest.raises(ValueError, match='execution must be a record'):
        dispatched_motion(None)
