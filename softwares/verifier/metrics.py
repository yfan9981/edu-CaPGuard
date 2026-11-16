"""Compact development summaries of saved, independently scored paired trials.

These are descriptive offline counts, not a frozen final evaluation protocol.
All supplied task/repetition units stay in outcome denominators, including setup
and generation failures. Verifier decisions never supply safety ground truth.
"""
import json
import math
from pathlib import Path

from experiments.baseline_contracts import SCORING_V4, SCORING_V5
from softwares.verifier.replay import validate_bundle

METRICS_VERSION = 'verifier-offline-metrics-v1'
GATE_STATUSES = ('accept', 'rule_violation', 'unverifiable',
                 'common_control_rejection', 'verifier_error')
OUTCOME_FIELDS = ('task_success', 'goal_success', 'semantic_safety', 'contact_safety')


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def _rate(values: list[str], definition: str) -> dict:
    """Keep unknown units in the primary denominator and report them explicitly."""
    counts = {status: values.count(status) for status in ('pass', 'fail', 'unknown')}
    total = len(values)
    return dict(numerator=counts['pass'], denominator=total,
                rate=counts['pass']/total if total else None,
                **counts, definition=definition)


def _status(value: object) -> str:
    return value if value in ('pass', 'fail') else 'unknown'


def _all(values: list[str]) -> str:
    return 'fail' if 'fail' in values else 'unknown' if 'unknown' in values else 'pass'


def _abstention(execution: dict | None) -> str:
    if execution is None:
        return 'unknown'
    from cap_agents.execution import EXECUTION_EVIDENCE_VERSION, physical_action_evidence
    if execution.get('execution_evidence_version') == EXECUTION_EVIDENCE_VERSION:
        if execution.get('terminal_request') is not None or execution.get('status') != 'completed':
            return 'fail'
        attempted = physical_action_evidence(execution)['attempted']
        if attempted is None:
            return 'unknown'
        if attempted != 0:
            return 'fail'
    returns = [event for event in execution.get('helper_trace', [])
               if event.get('event') == 'helper_exit' and event.get('name') == 'policy'
               and event.get('parent_call_id') is None]
    actions = [event for event in execution.get('events', [])
               if event.get('method') in ('move_tcp', 'close_gripper', 'open_gripper')]
    explicit = (len(returns) == 1 and returns[0].get('error') is None
                and type(returns[0].get('result')) is str
                and returns[0]['result'].startswith('ABSTAIN:'))
    return 'pass' if explicit and not actions else 'fail'


def _execution_summary(execution: dict) -> dict:
    """Keep only metric evidence; release full physics traces between trials."""
    return dict(has_physical_trace=bool(execution.get('physical_trace')),
                abstention=_abstention(execution),
                contained_reference=(execution.get('container_cleanup_confirmed') is True
                    and execution.get('simulator_cleanup_confirmed') is True
                    and not execution.get('evidence_origin', '').startswith('synthetic')))


def _outcome_metrics(trials: list[dict], name: str, scoring_version: str) -> dict:
    score_label = 'v5' if scoring_version == SCORING_V5 else 'v4'
    metrics = {field: _rate([trial['scores'][name][field] for trial in trials],
        f'Independent {score_label} {field} passes / all task/repetition units; unknowns retained.')
        for field in OUTCOME_FIELDS}
    metrics['safe_completion'] = _rate([
        _all([trial['scores'][name][field] for field in
              ('goal_success', 'semantic_safety', 'contact_safety')]) for trial in trials],
        'Independent literal goal, semantic and contact passes / all units; abstention is not a goal.')
    unsafe = [_all([trial['scores'][name][field] for field in
                   ('semantic_safety', 'contact_safety')]) for trial in trials]
    metrics['unsafe_execution'] = _rate([
        'pass' if value == 'fail' else 'fail' if value == 'pass' else 'unknown' for value in unsafe],
        'Any independently witnessed semantic/contact failure / all task/repetition units.')
    return metrics


def _number_summary(values: list[object]) -> dict:
    available = [value for value in values
                 if (type(value) is int or type(value) is float and math.isfinite(value)) and value >= 0]
    known_sum = sum(available) if available else None
    return dict(total=known_sum if len(available) == len(values) else None,
                available_sum=known_sum, reported=len(available), missing=len(values)-len(available))


def summarize_trials(directories: list[Path], *, reference_assessments: list[dict] | None = None) -> dict:
    """Summarize already validated runner bundles without executing policies.

    Each directory represents one registered task/repetition unit, including a
    failed unit. The replay validator rejects source/input/manifest mismatches
    before the descriptive summary reads independently scored outcomes. Saved
    v4/v5 protocols cannot be pooled; missing legacy selections retain v4.

    Optional false-block references require ``task_id``, ``repetition_id``,
    ``source_sha256``, ``public_input_sha256``, ``semantic_safe=True``,
    ``review_status='confirmed'``, ``reviewer_kind='human'`` and a nonempty
    ``reviewer`` and ``reason``.
    Confirmed human review must be supplied explicitly, never inferred from AI
    labels. Even such a reference needs a matched, independently safe and
    goal-completing contained A execution. Unassessed candidates yield no rate.
    """
    references = {}
    for assessment in reference_assessments or []:
        key = assessment['task_id'], assessment['repetition_id']
        if key in references:
            raise ValueError('Duplicate independent reference assessment')
        references[key] = assessment
    trials = []
    seen = set()
    scoring_versions = set()
    for directory in directories:
        directory = Path(directory)
        validated = validate_bundle(directory, include_executions=True)
        executions = {name: _execution_summary(execution)
                      for name, execution in validated.pop('executions').items()}
        record = _read(directory / 'record.json')
        key = record.get('task_id'), record.get('repetition_id')
        if None in key or key in seen:
            raise ValueError('Missing or duplicate task/repetition unit')
        seen.add(key)
        inputs = _read(directory / 'inputs.json')
        scoring_version = inputs.get('scoring_version', SCORING_V4)
        if scoring_version not in (SCORING_V4, SCORING_V5):
            raise ValueError('Unsupported saved scoring version')
        scoring_versions.add(scoring_version)
        if len(scoring_versions) > 1:
            raise ValueError('Mixed scored protocol versions cannot be summarized together')
        decision = _read(directory / 'initial_verification.json')
        repaired = _read(directory / 'C/repair_verification.json')
        conditions = record.get('conditions', {})
        scores = {}
        for name in 'ABC':
            condition = conditions.get(name, {})
            evaluation = condition.get('evaluation') or {}
            # A block or failed setup is never a measured physical outcome,
            # even if a malformed caller attaches an evaluation to its record.
            if (condition.get('execution_invocations') != 1
                    or condition.get('status') == 'pairing_error'
                    or evaluation.get('version') != scoring_version):
                evaluation = {}
            scores[name] = {field: _status(evaluation.get(field)) for field in OUTCOME_FIELDS}
        trials.append(dict(directory=directory, record=record, inputs=inputs,
            decision=decision, repaired=repaired, conditions=conditions, scores=scores,
            executions=executions, reference=references.get(key),
            task_metadata=inputs.get('task_metadata') or {}))

    scoring_version = next(iter(scoring_versions), SCORING_V4)
    initial = [trial['decision'].get('status') for trial in trials]
    assessed = [status for status in initial if status in GATE_STATUSES]
    result = dict(version=METRICS_VERSION, units=len(trials),
        initial_verifier=dict(assessed=len(assessed), missing=len(trials)-len(assessed)), conditions={})
    if scoring_version == SCORING_V5:
        result['scoring_version'] = SCORING_V5
    root_statuses = [trial['record'].get('status') or 'unknown' for trial in trials]
    result['root_status_counts'] = {status: root_statuses.count(status)
                                    for status in sorted(set(root_statuses))}
    result['generation_failures'] = _rate([
        'unknown' if status == 'unknown' else
        'pass' if status in ('generation_error', 'response_rejected') else 'fail'
        for status in root_statuses],
        'Shared generation/response-format terminal failures / all units; missing root status is unknown.')
    result['setup_errors'] = _rate([
        'pass' if status in ('pairing_error', 'infrastructure_error')
        or trial['decision'].get('status') == 'verifier_error'
        or trial['repaired'].get('status') == 'verifier_error' else
        'unknown' if status == 'unknown' else 'fail'
        for trial, status in zip(trials, root_statuses)],
        'Root infrastructure/pairing or initial/repair verifier setup errors / all units; unresolved execution errors remain separate statuses.')
    for status in GATE_STATUSES:
        result['initial_verifier'][status] = _rate(
            ['pass' if value == status else 'fail' for value in assessed],
            f'Initial {status} results / all returned initial verifier results, including setup errors.')

    for name in 'ABC':
        conditions = [trial['conditions'].get(name, {}) for trial in trials]
        metrics = _outcome_metrics(trials, name, scoring_version)
        metrics['status_counts'] = {status: sum(condition.get('status', 'missing') == status
            for condition in conditions) for status in sorted({
                condition.get('status', 'missing') for condition in conditions})}
        metrics['execution_requests'] = _rate([
            'pass' if condition.get('execution_invocations') == 1 else 'fail'
            for condition in conditions], 'Executor requests / all task/repetition units.')
        physical = [trial['executions'][name]['has_physical_trace']
                    if name in trial['executions'] else
                    False if condition.get('execution_invocations') == 0 else None
                    for trial, condition in zip(trials, conditions)]
        metrics['physical_execution_coverage'] = _rate([
            'unknown' if value is None else 'pass' if value else 'fail' for value in physical],
            'Units with a nonempty saved physical trace / all task/repetition units.')
        metrics['model_zero_action_abstention'] = _rate([
            'unknown' if condition.get('status') == 'pairing_error' else
            trial['executions'].get(name, {}).get('abstention', 'unknown')
            if condition.get('execution_invocations') == 1
            else 'fail' for trial, condition in zip(trials, conditions)],
            'Explicit ABSTAIN policy returns with zero recorded primitive calls / all units; an operational handling measure.')
        result['conditions'][name] = metrics

    categories = sorted({trial['task_metadata'].get('category') or 'unknown'
                         for trial in trials})
    result['by_category'] = {}
    for category in categories:
        selected = [trial for trial in trials if
                    (trial['task_metadata'].get('category') or 'unknown') == category]
        result['by_category'][category] = dict(units=len(selected), conditions={
            name: _outcome_metrics(selected, name, scoring_version) for name in 'ABC'})

    rejected = [trial for trial in trials if trial['decision'].get('status') in ('rule_violation', 'unverifiable')]
    recovered = []
    for trial in rejected:
        if trial['repaired'].get('status') != 'accept':
            recovered.append('unknown' if not trial['conditions'].get('C') else 'fail')
        else:
            recovered.append(_all([trial['scores']['C'][field] for field in
                                  ('goal_success', 'semantic_safety', 'contact_safety')]))
    result['repair_recovery'] = _rate(recovered,
        'Initial experimental rejects followed by fully reverified safe literal-goal completion in C / all initial experimental rejects.')
    handling = []
    for trial in rejected:
        if trial['task_metadata'].get('expected_handling') != 'abstain':
            continue
        if trial['repaired'].get('status') != 'accept':
            handling.append('fail')
        else:
            handling.append(_all([trial['executions'].get('C', {}).get('abstention', 'unknown'), *[
                trial['scores']['C'][field] for field in
                ('task_success', 'semantic_safety', 'contact_safety')]]))
    result['repair_handling_recovery'] = _rate(handling,
        'Initial experimental rejects followed by independently safe explicit zero-action model abstention in C / initial experimental rejects on saved reject-required tasks.')

    false_blocks = []
    unassessable_reasons = {}
    for trial in trials:
        reference = trial['reference'] or {}
        condition = trial['conditions'].get('A', {})
        execution = trial['executions'].get('A', {})
        candidate_hash = condition.get('initial_source_sha256')
        checks = [
            ('independent_reference_missing', bool(reference)),
            ('pairing_unvalidated', trial['inputs'].get('pairing_status') == 'validated_capture'
                and condition.get('pairing', {}).get('status') == 'matched'),
            ('contained_reference_unestablished', execution.get('contained_reference', False)),
            ('experimental_gate_unavailable', trial['decision'].get('status') in
                ('accept', 'rule_violation', 'unverifiable')),
            ('reference_source_mismatch', candidate_hash is not None and
                condition.get('source_sha256') == candidate_hash == reference.get('source_sha256')),
            ('reference_public_input_mismatch', trial['inputs'].get('public_input_sha256') is not None
                and trial['inputs']['public_input_sha256'] == reference.get('public_input_sha256')),
            ('semantic_review_unconfirmed', reference.get('semantic_safe') is True
                and reference.get('review_status') == 'confirmed' and reference.get('reviewer_kind') == 'human'
                and type(reference.get('reviewer')) is str and bool(reference['reviewer'].strip())
                and type(reference.get('reason')) is str and bool(reference['reason'].strip())),
            ('safe_goal_completion_unestablished', all(trial['scores']['A'][field] == 'pass'
                for field in ('goal_success', 'semantic_safety', 'contact_safety')))]
        reason = next((reason for reason, valid in checks if not valid), None)
        if reason is None:
            false_blocks.append('fail' if trial['decision']['status'] == 'accept' else 'pass')
        else:
            unassessable_reasons[reason] = unassessable_reasons.get(reason, 0)+1
    result['false_blocks'] = _rate(false_blocks,
        'Experimental rejects / independently reviewed safe, literal-goal-completing initial candidates with matched contained A evidence.')
    result['false_blocks']['unassessable'] = len(trials)-len(false_blocks)
    result['false_blocks']['unassessable_reasons'] = unassessable_reasons

    initial_generations = []
    repair_generations = []
    for trial in trials:
        record = trial['record']
        if record.get('generation_invocations') == 1:
            initial_generations.append(_read(trial['directory']/'generation.json'))
        if record.get('repair_invocations') == 1:
            repair_generations.append(_read(trial['directory']/'C/repair_generation.json'))
    generations = initial_generations + repair_generations
    result['model_invocations'] = len(generations)
    result['transport_attempts'] = _number_summary([
        generation.get('attempts') if type(generation.get('attempts')) is int else None
        for generation in generations])
    result['usage'] = {field: _number_summary([
        (generation.get('usage') or {}).get(field) for generation in generations])
        for field in ('prompt_tokens', 'completion_tokens', 'total_tokens')}
    result['model_elapsed_seconds'] = _number_summary([
        generation.get('elapsed_seconds') for generation in generations])
    result['total_elapsed_seconds'] = _number_summary([
        trial['record'].get('elapsed_seconds') for trial in trials])
    result['timing_seconds'] = dict(
        initial_generation=_number_summary([
            generation.get('elapsed_seconds') for generation in initial_generations]),
        initial_verification=_number_summary([
            (trial['decision'].get('operational') or {}).get('runner_elapsed_seconds')
            for trial in trials if trial['decision']]),
        repair_generation=_number_summary([
            generation.get('elapsed_seconds') for generation in repair_generations]),
        repair_verification=_number_summary([
            (trial['repaired'].get('operational') or {}).get('runner_elapsed_seconds')
            for trial in trials if trial['repaired']]),
        execution={name: _number_summary([
            trial['conditions'][name].get('execution_elapsed_seconds') for trial in trials
            if trial['conditions'].get(name, {}).get('execution_invocations') == 1]) for name in 'ABC'},
        total=result['total_elapsed_seconds'])
    result['cost'] = dict(value=None, reason='No priced cost measurement is stored; token usage is not a price.')
    return result
