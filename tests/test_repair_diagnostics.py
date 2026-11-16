"""Concrete code-language diagnostics are public repair inputs, not model judgments."""
import pytest

from softwares.verifier.code_checks_v2 import verify_code
from softwares.verifier.runner_v2 import repair_feedback
from softwares.verifier.repair_evidence import verifier_failure_diagnosis, directed_repair_requirements
from softwares.verifier.test_snapshot import synthetic_snapshot


@pytest.mark.parametrize('source,detail,line', [
    ('def policy():\n    xs = (x for x in [1])\n', 'GeneratorExp', 2),
    ('def policy():\n    getattr({}, \"keys\")\n', 'getattr', 2),
    ('def __helper():\n    pass\ndef policy():\n    pass\n', "'__helper'", 1),
    ('def policy():\n    def nested(a=1):\n        pass\n', 'function signature', 2),
    ('def policy():\n    move_tcp()\n', '1 positional arguments', 2),
    ('def policy(:\n    pass\n', 'invalid syntax', 1),
    ('import math\ndef policy():\n    return math.floor(1.5)\n', 'math.floor', 3),
    ('import numpy as np\ndef policy():\n    return np.acos(1)\n', 'numpy.acos', 3),
    ('from math import floor\ndef policy():\n    pass\n', 'math.floor', 1),
    ('def helper(x):\n    return x\ndef policy():\n    helper()\n', 'helper requires 1', 4),
    ('import os\ndef policy():\n    pass\n', "'os'", 1),
])
def test_language_error_is_specific_located_and_reaches_public_projection(source, detail, line):
    gate = verify_code(source, synthetic_snapshot(), request={'references': []}, initial_tcp_m=[.4,0,.3])
    assert gate['decision'] == 'reject' and gate['feedback']['code'] == 'whole_source_validation'
    assert gate['operational']['worker_started'] is False
    feedback = repair_feedback(gate['feedback'])
    assert detail in feedback['reason'] and detail in feedback['source_error']['message']
    assert feedback['location']['line'] == feedback['source_error']['line'] == line
    assert type(feedback['location']['column']) is int
    assert feedback['source_error']['source_line'] == source.splitlines()[line-1]


def test_repair_diagnostics_do_not_copy_private_rule_or_observation_fields():
    feedback = dict(check='functions', code='whole_source_validation', reason='unsupported ListComp',
        location=dict(line=2,column=4,helper_stack=['PRIVATE_STACK']),
        evidence=dict(private='PRIVATE_OBSERVATION', source_error=dict(type='ValueError',
            message='unsupported ListComp', line=2,column=4,private='PRIVATE_RULE')))
    projected = repair_feedback(feedback)
    assert 'PRIVATE' not in str(projected)
    assert projected['source_error']['message'] == 'unsupported ListComp'
    assert 'source_error' not in repair_feedback(feedback, source_diagnostics=False)


def test_argument_feedback_includes_only_public_resolved_request_and_reason():
    feedback = dict(check='arguments', code='invalid_api_request', reason='invalid TCP',
        location=dict(line=4, column=4), evidence=dict(private='DO_NOT_COPY', actual=dict(
            reason='TCP outside finite closed bounds', private='DO_NOT_COPY',
            request=dict(id=2, method='move_tcp', args=[[.7, 0, .2]], private='DO_NOT_COPY'))))
    projected = repair_feedback(feedback)
    assert projected['argument_error'] == dict(reason='TCP outside finite closed bounds',
        method='move_tcp', args=[[.7, 0, .2]])
    assert 'DO_NOT_COPY' not in str(projected)
    assert 'argument_error' not in repair_feedback(feedback, detailed_diagnostics=False)


def test_verifier_explanation_retains_the_actual_call_rule_and_location_without_private_state():
    public = synthetic_snapshot()
    public['task_context']['rules']['workspace_m'] = [[.2, .65], [-.3, .3], [.015, .4]]
    gate = dict(feedback=dict(check='arguments', code='invalid_api_request',
        reason='TCP outside finite closed bounds', location=dict(line=2, column=4),
        evidence=dict(private='DO_NOT_SEND')), preflight=dict(events=[dict(
            method='move_tcp', args=[[.7, 0, .2]], location=dict(line=2, column=4))]),
        private='DO_NOT_SEND')
    result = verifier_failure_diagnosis(gate, public, 'def policy():\n    move_tcp([.7, 0, .2])\n')
    assert result['phase'] == 'arguments'
    assert result['resolved_call'] == dict(method='move_tcp', args=[[.7, 0, .2]])
    assert result['source_location']['line'] == 2
    assert result['source_line'] == '    move_tcp([.7, 0, .2])'
    assert result['public_limits']['workspace_m'][0] == [.2, .65]
    assert 'DO_NOT_SEND' not in str(result)


def test_directed_repair_targets_earliest_failure_and_keeps_private_fields_out():
    gate = dict(feedback=dict(reason='source error', location=dict(line=2, column=4,
        helper_stack=['PRIVATE_STACK']), evidence=dict(private='PRIVATE_SCORER')))
    safety = dict(violations=[dict(rule='bottle_not_upright', step=20, phase='transfer'),
                              dict(rule='bottle_not_upright', step=7, phase='lift')])
    result = directed_repair_requirements(gate, safety, None)
    first = next(item for item in result['edit_focus'] if item['kind'] == 'earliest_safety_violation')
    assert first['witness']['step'] == 7 and first['witness']['phase'] == 'lift'
    assert 'earlier lift failure' in first['requirement']
    assert 'list.sort' in str(result['acceptance_conditions'])
    assert '5-degree' in str(result['acceptance_conditions'])
    assert 'PRIVATE' not in str(result)


@pytest.mark.parametrize('method,error,check,decision,expected', [
    ('close_gripper', 'Grasp failed: no two-pad contact in 480 steps', 'isolated_physics', 'reject', True),
    ('move_tcp', 'Grasp lost: two-pad contact absent', 'isolated_physics', 'reject', False),
    ('close_gripper', 'unknown object', 'isolated_physics', 'reject', False),
    ('close_gripper', 'Grasp failed: no two-pad contact in 480 steps', 'arguments', 'reject', False),
    ('close_gripper', 'Grasp failed: no two-pad contact in 480 steps', 'isolated_physics', 'accept', False),
])
@pytest.mark.parametrize('version',['evidence-directed-repair-v2','evidence-directed-repair-v3'])
def test_grasp_advice_requires_a_witness_and_preserves_historical_lowering(version,method,error,check,decision,expected):
    gate = dict(decision=decision, feedback=dict(check=check, code='isolated_policy_runtime_error',
        reason='Recorded failure', location=dict(line=4,column=0,private='PRIVATE_LABEL'),
        evidence=dict(rehearsal=dict(failed_action=dict(method=method,error=error)))))
    result = directed_repair_requirements(gate, None, None,version=version)
    advice = [item for item in result['edit_focus'] if item['kind']=='grasp_contact_not_established']
    assert bool(advice) is expected
    assert 'PRIVATE_LABEL' not in str(result)
    if expected:
        if version=='evidence-directed-repair-v2':
            assert 'lower contact point' in advice[0]['requirement']
            assert 'lift upward' in advice[0]['requirement']
            assert 'clearance from the support' in advice[0]['requirement']
        else:
            assert 'does not identify the cause' in advice[0]['requirement']
            assert 'Do not close at a clearance waypoint' in advice[0]['requirement']
            assert 'lower contact point' not in advice[0]['requirement']
