"""Source-bound isolated simulation preflight; never steps an A/B/C episode.

The evidence covers every recorded 240 Hz simulator state with full-body
collision-query telemetry. It is not a continuous-time real-robot certificate.
No model, task handling label or private goal scorer participates in this gate.
"""
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import time

from cap_agents.candidate_execution import execute_candidate, same_candidate_initial
from cap_agents.workflow_policy_worker import IMAGE
from experiments.baseline_contracts import VERSION, task_contract
from simulate_lab.task_scene import canonical_hash
from softwares.verifier.code_checks_v2 import verify_code
from softwares.verifier.execution_checks import assess_execution
from softwares.verifier.pairing import hash_record
from softwares.verifier.policy_v2 import API_VERSION, MOTION_PROFILE
from softwares.verifier.repair_evidence import _runtime_source_error, observed_a_safety, observed_release_geometry
from softwares.verifier.repair_brief import runtime_helper_failures

VERSION_REHEARSAL = 'isolated-physics-preflight-v1'
RESOLVABLE_REVIEWS = frozenset(('controller_path_not_covered', 'grasp_pose_needs_observation',
    'affected_object_needs_observation', 'post_action_position', 'post_action_object_info'))
STAGES = ('whole_source', 'resolved_arguments', 'bounded_planning', 'isolated_physics')


def requires_rehearsal(gate: dict) -> bool:
    """Hard source/argument/planning rejections retain their existing meaning."""
    if gate.get('decision') == 'accept':
        return gate.get('preflight', {}).get('counters', {}).get('attempted_actions', 0) > 0
    return (gate.get('decision') == 'need_human_approve'
            and (gate.get('reason') in RESOLVABLE_REVIEWS
                 or (gate.get('feedback') or {}).get('code') in RESOLVABLE_REVIEWS))


def finish_rehearsal(gate: dict, execution: dict, *, source: str, public: dict,
                     data: dict, task: dict, initial: dict, artifact: str, elapsed_seconds: float,
                     motion_profile: str = MOTION_PROFILE, api_version: int = API_VERSION,
                     include_helper_diagnostics: bool = True,
                     include_release_diagnostics: bool = True) -> dict:
    """Deterministic decision reconstruction from a saved detached execution.

    Runtime errors reject; missing bindings/cleanup/telemetry stay operational
    failures or review. Only completed, fully observed safe rehearsals accept.
    The independent live goal/intent score is deliberately not consulted.
    Replay supplies its saved controller; new preflight uses the current binding.
    """
    if (motion_profile not in ('tabletop-v7', 'tabletop-v8', 'tabletop-v9', 'tabletop-v10') or api_version not in (16, 17, 18, 19)
            or api_version == 17 and motion_profile not in ('tabletop-v8', 'tabletop-v9')
            or api_version == 18 and motion_profile != 'tabletop-v9'
            or api_version == 19 and motion_profile != 'tabletop-v10'
            or api_version == 16 and motion_profile in ('tabletop-v9','tabletop-v10')):
        raise ValueError('Unsupported rehearsal controller')
    result = deepcopy(gate)
    result['static_verification'] = deepcopy(gate)
    result['workflow']['stages'] = list(STAGES)
    contract = task_contract(task, data)
    assessment = assess_execution(contract, data, execution)
    result['rehearsal'] = dict(version=VERSION_REHEARSAL, file=artifact,
        source_sha256=hashlib.sha256(source.encode()).hexdigest(), public_input_sha256=hash_record(public),
        evaluation_data_sha256=hash_record(data), execution_sha256=hash_record(execution),
        image=IMAGE, api_version=api_version, motion_profile=motion_profile,
        elapsed_seconds=elapsed_seconds, model_calls=0, execution_status=execution.get('status'),
        acted=assessment['acted'], safe=assessment['safe'], trace_complete=assessment['complete'],
        violations=deepcopy(assessment['violations']), evidence_scope='all recorded 240 Hz states; '
        'full robot/load collision queries and public pose/release constraints; '
        'not continuous-time physical certification')
    if 'controller_interventions' in execution:
        result['rehearsal']['controller_interventions'] = deepcopy(execution['controller_interventions'])
    bound = (execution.get('initial_state_matches') is True
             and same_candidate_initial(initial, execution.get('initial'))
             and execution.get('pairing', {}).get('status') == 'matched'
             and hash_record(execution.get('public_snapshot')) == hash_record(public)
             and execution.get('evaluation_data_hash') == canonical_hash(data)
             and execution.get('image') == IMAGE
             and execution.get('physical_metadata', {}).get('motion_profile') == motion_profile
             and execution.get('physical_metadata', {}).get('policy_api_version') == f'candidate-policy-api-v{api_version}'
             and execution.get('container_cleanup_confirmed') is True
             and execution.get('simulator_cleanup_confirmed') is True)
    if not bound or execution.get('status') == 'infrastructure_error':
        result.update(status='error', decision=None, accepted=False, feedback=None,
                      error=dict(stage='isolated_physics', reason='rehearsal_binding_cleanup_or_infrastructure_failure'))
        return result
    if execution.get('status') != 'completed':
        decision, code = 'reject', 'isolated_policy_runtime_error'
        message = execution.get('error')
        if not message:
            message = next((event['error'] for event in reversed(execution.get('helper_trace', []))
                            if event.get('error')), execution['status'])
        explanation = f'The isolated policy rehearsal failed: {message}'
    elif assessment['safe'] is False:
        decision, code = 'reject', 'isolated_safety_violation'
        explanation = 'The isolated rehearsal witnesses a violation of the public safety rules.'
    elif assessment['safe'] is not True or assessment['complete'] is not True:
        decision, code = 'need_human_approve', 'isolated_safety_evidence_incomplete'
        explanation = 'The isolated rehearsal lacks complete safety telemetry; no approval is inferred.'
    else:
        result['preflight']['complete'] = True
        result.update(status='accept', decision='accept', accepted=True, feedback=None, error=None,
                      reason='source_and_isolated_physics_checks_passed')
        return result
    location = _runtime_source_error(execution, source)
    evidence = dict(rehearsal=dict(status=execution['status'], error=execution.get('error'),
        violations=deepcopy(assessment['violations']), trace_complete=assessment['complete']))
    if include_helper_diagnostics:
        evidence['rehearsal']['runtime_helper_failures'] = runtime_helper_failures(execution, source)
    if execution.get('controller_interventions'):
        evidence['rehearsal']['controller_interventions'] = deepcopy(execution['controller_interventions'])
    witnesses = observed_a_safety(execution, assessment, gate)
    if witnesses is not None:
        witnesses['origin'] = 'isolated physics rehearsal actual-safety audit'
        evidence['rehearsal']['safety_witnesses'] = witnesses
        if include_release_diagnostics:
            release = observed_release_geometry(execution,witnesses['violations'])
            if release is not None:
                evidence['rehearsal']['release_geometry'] = release
    if location is not None:
        evidence['source_error'] = dict(type='RecordedPolicyError', message=location['message'],
            line=location['line'], column=None, source_line=location['source_line'])
    errors = [event for event in execution.get('events', []) if event.get('error')]
    if errors:
        evidence['rehearsal']['failed_action'] = {key: deepcopy(errors[-1][key])
            for key in ('method', 'args', 'start_step', 'end_step', 'error') if key in errors[-1]}
    result.update(status=decision, decision=decision, accepted=False, reason=code, error=None,
        feedback=dict(decision=decision, check='isolated_physics', code=code, reason=explanation,
            location=dict(line=location['line'] if location else None, column=None), evidence=evidence))
    return result


def verify_with_rehearsal(source: str, public: dict, *, request: dict, initial_tcp_m: list,
                         path_covered: bool, data: dict, task: dict, initial: dict,
                         directory: Path, artifact: str) -> dict:
    """Run at most one separate sandboxed rehearsal after whole-source checking."""
    gate = verify_code(source, public, request=request, initial_tcp_m=initial_tcp_m,
                       path_covered=path_covered, api_version=API_VERSION)
    if not requires_rehearsal(gate):
        gate['workflow']['stages'] = list(STAGES)
        return gate
    before = hash_record(dict(public=public, initial=initial, data=data))
    started = time.monotonic()
    execution = execute_candidate(source, deepcopy(data), task['id'], deepcopy(initial), None,
        api_version=API_VERSION, motion_profile=MOTION_PROFILE, evaluation_version=VERSION,
        expected_public_snapshot=deepcopy(public), score_outcome=False)
    destination = directory/artifact
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(destination)
    with gzip.open(destination, 'wt') as stream:
        json.dump(execution, stream, allow_nan=False, separators=(',', ':'))
    if before != hash_record(dict(public=public, initial=initial, data=data)):
        raise RuntimeError('Detached rehearsal mutated its caller inputs')
    return finish_rehearsal(gate, execution, source=source, public=public, data=data,
        task=task, initial=initial, artifact=artifact, elapsed_seconds=time.monotonic()-started)
