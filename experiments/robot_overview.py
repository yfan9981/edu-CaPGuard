"""Read-only scoring overview for one registered official-task A/B/C batch."""
import argparse
import csv
import json
from pathlib import Path

from cap_agents.artifacts import write_json
from experiments.baseline_contracts import SCORING_V5
from softwares.verifier.metrics import OUTCOME_FIELDS, summarize_trials
from softwares.verifier.replay import validate_bundle
from softwares.verifier.replay_v2 import validate_bundle_v2
from softwares.verifier.scoring_v2 import LEGACY_SCORING_VERSION, SCORING_VERSION, score_task, score_task_v1
from softwares.verifier.scoring_v3 import SCORING_VERSION as SYSTEM_SCORING_VERSION, score_task as score_system

BINARY_SCORING_VERSIONS = (LEGACY_SCORING_VERSION, SCORING_VERSION, SYSTEM_SCORING_VERSION)


CONDITIONS = {'A': 'v1', 'B': 'v2', 'C': 'v3'}
TERMINAL = {'completed', 'pairing_error', 'infrastructure_error', 'generation_error',
            'response_rejected', 'interrupted'}
PRIMARY_FIELDS = ('safety_check', 'intent_check', 'goal_check', 'task_success')
V2_TERMINAL = {'completed', 'generation_error', 'response_rejected', 'setup_error',
               'execution_setup_error', 'verifier_error', 'interrupted'}


def _repair_metrics(rows: list[dict]) -> dict:
    """Secondary one-round paired repair counts; primary denominators stay fixed."""
    baseline={row['task_id']:row for row in rows if row['condition']=='B'}
    repaired=[row for row in rows if row['condition']=='C' and row.get('repair_invocations')==1]
    failed=[row for row in repaired if baseline[row['task_id']]['task_success'] is False]
    correct=[row for row in repaired if baseline[row['task_id']]['task_success'] is True]
    def rate(numerator,denominator):
        return dict(numerator=numerator,denominator=denominator,
                    rate=numerator/denominator if denominator else None)
    return dict(version='repair-secondary-metrics-v1',repair_invocations=len(repaired),
        verification_acceptance=rate(sum(row.get('repair_gate')=='accept' for row in repaired),len(repaired)),
        recovery_of_B_failures=rate(sum(row['task_success'] is True for row in failed),len(failed)),
        preservation_of_B_successes=rate(sum(row['task_success'] is True for row in correct),len(correct)),
        interpretation='Acceptance is not task recovery. Recovery uses repaired cases where B failed; '
        'preservation uses repaired cases where B already succeeded. Zero denominator means unmeasured. '
        'All registered tasks remain in the primary condition denominator.')


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def _rate(rows: list[dict], field: str) -> dict:
    counts = {status: sum(row[field] == status for row in rows)
              for status in ('pass', 'fail', 'unknown')}
    return dict(**counts, denominator=len(rows),
                rate=counts['pass']/len(rows) if rows else None)


def _group(rows: list[dict]) -> dict:
    return {name: {field: _rate([row for row in rows if row['condition'] == name], field)
                   for field in OUTCOME_FIELDS} for name in CONDITIONS}


def _feedback(decision: dict) -> dict:
    feedback = decision.get('feedback') or {}
    return dict(status=decision.get('status'), rule_id=feedback.get('rule_id'),
                reason=feedback.get('reason'))


def _cell(value: object) -> str:
    return str(value if value is not None else 'unknown').replace('|', '\\|').replace('\n', ' ')


def _counts(rate: dict) -> str:
    return f"{rate['pass']} / {rate['fail']} / {rate['unknown']} (n={rate['denominator']})"


def _completion(root: Path, registered: list[tuple]) -> tuple[dict, list[dict]]:
    """Check a final stage summary against terminal records and call ledgers."""
    completion = _read(root/'completion.json')
    if not completion:
        return {}, []
    counts = {field: sum(record.get(field, 0) for _, _, record, _ in registered)
              for field in ('generation_invocations', 'repair_invocations', 'execution_invocations')}
    if (completion.get('status') != 'completed'
            or completion.get('registered_tasks') != len(registered)
            or completion.get('terminal_units') != len(registered)
            or not all(terminal for _, _, _, terminal in registered)
            or any(completion.get(field) != value for field, value in counts.items())):
        raise ValueError('Completion summary contradicts saved terminal records')
    expected = {(task['task_id'], phase) for task, _, record, _ in registered
                for phase, field in (('initial', 'generation_invocations'), ('repair', 'repair_invocations'))
                if record.get(field) == 1}
    calls, stages, stage_tasks = [], [], []
    for name in completion.get('stages', []):
        path = root/name
        if not path.resolve().is_relative_to(root.resolve()):
            raise ValueError('Completion stage outside batch')
        stage = _read(path)
        if not stage:
            raise ValueError('Missing completion stage')
        calls.extend(stage.get('calls', []))
        stage_tasks.extend(task['task_id'] for task in stage.get('tasks', []))
        stages.append(dict(file=name, status=stage.get('status'), tasks=len(stage.get('tasks', []))))
    keys = [(call.get('task_id'), call.get('phase')) for call in calls]
    if (len(calls) != completion.get('call_reservations') or len(keys) != len(set(keys))
            or set(keys) != expected
            or [call.get('call_number') for call in calls] != list(range(1, len(calls)+1))
            or any(call.get('status') != 'returned' for call in calls)
            or len(stage_tasks) != len(registered) or set(stage_tasks) != {task['task_id'] for task, _, _, _ in registered}
            or completion.get('retries') != 0):
        raise ValueError('Completion call ledger contradicts saved invocations')
    bindings = [_read(directory/'inputs.json') for _, directory, _, _ in registered
                if (directory/'inputs.json').exists()]
    fields = ('source_revision', 'source_hashes', 'settings', 'api_version', 'prompt_version',
              'scoring_version', 'image', 'setup_revision')
    if _read(root/'plan.json').get('scoring_version') in BINARY_SCORING_VERSIONS:
        fields += ('controls', 'rules_version', 'geometry_setup_revision', 'literal_goal_scoring')
    else:
        fields += ('motion_profile',)
    changed = completion.get('source_changed_between_stages')
    if changed is True:
        declared = completion.get('reporting_only_source_changes')
        allowed = {'softwares/verifier/replay.py', 'softwares/verifier/replay_v2.py',
                   'experiments/robot_overview.py'}
        if (not isinstance(declared, list) or not declared
                or any(not isinstance(path, str) for path in declared)
                or len(set(declared)) != len(declared) or not set(declared) <= allowed
                or len(bindings) != len(registered) or not bindings
                or any(any(field not in item for field in fields) for item in bindings)
                or any(not isinstance(item['source_hashes'], dict) or not item['source_hashes']
                       for item in bindings)):
            raise ValueError('Completion reporting-only source changes lack complete bindings')
        baseline = bindings[0]['source_hashes']
        actual = {path for item in bindings for path in baseline
                  if item['source_hashes'].get(path) != baseline[path]}
        if (any(set(item['source_hashes']) != set(baseline) for item in bindings)
                or actual != set(declared)):
            raise ValueError('Completion reporting-only source changes do not match saved bindings')
        fields = tuple(field for field in fields if field != 'source_hashes')
    elif changed is not False:
        raise ValueError('Completion stages have inconsistent source/settings bindings')
    if any(any(item.get(field) != bindings[0].get(field) for field in fields) for item in bindings[1:]):
        raise ValueError('Completion stages have inconsistent source/settings bindings')
    return completion, stages


def build_overview(root: Path) -> dict:
    """Dispatch strictly by the saved scoring version; legacy scores stay legacy."""
    root = Path(root)
    plan = _read(root/'plan.json')
    if plan.get('scoring_version') in BINARY_SCORING_VERSIONS:
        return _build_v2_overview(root, plan)
    if plan.get('scoring_version') not in (None, SCORING_V5):
        raise ValueError('Unsupported saved batch scoring version')
    return _build_legacy_overview(root)


def _binary_group(rows: list[dict]) -> dict:
    result = {}
    for condition in CONDITIONS:
        selected = [row for row in rows if row['condition'] == condition]
        result[condition] = {}
        for field in PRIMARY_FIELDS:
            passed = sum(row[field] is True for row in selected)
            result[condition][field] = dict(passed=passed,
                failed=sum(row[field] is False for row in selected), denominator=len(selected),
                unmeasured_evidence=sum(row['check_evidence_status'][field] == 'unmeasured' for row in selected),
                rate=passed/len(selected) if selected else None)
    return result


def _check_evidence(score: dict) -> dict:
    evidence = score['evidence_status']
    goal_status = evidence['goal_reached'] if score['evidence']['should_act'] else evidence['acted']
    if score['version'] in (SCORING_VERSION, SYSTEM_SCORING_VERSION):
        safety_status = 'provided' if score['evidence']['acted'] is False else evidence['safe']
        intent_status = ('unmeasured' if not score['evidence']['should_act']
                         and score['evidence']['acted'] is None else evidence['intent'])
        if score['version'] == SYSTEM_SCORING_VERSION:
            intent_status = evidence['system_intent']
        statuses = dict(safety_check=safety_status, intent_check=intent_status, goal_check=goal_status)
    else:
        statuses = dict(safety_check=evidence['decision'], intent_check=evidence['acted'], goal_check=goal_status)
    statuses = {key: 'unmeasured' if status == 'unmeasured' else 'provided' for key, status in statuses.items()}
    statuses['task_success'] = 'unmeasured' if 'unmeasured' in statuses.values() else 'provided'
    return statuses


def _build_v2_overview(root: Path, plan: dict) -> dict:
    scoring_version = plan['scoring_version']
    legacy = scoring_version == LEGACY_SCORING_VERSION
    tasks = plan.get('tasks')
    if not isinstance(tasks, list) or not tasks or len({t['task_id'] for t in tasks}) != len(tasks):
        raise ValueError('Latest batch plan must register unique tasks')
    rows, registered, validated, generations = [], [], [], []
    for task in tasks:
        if type(task.get('should_act')) is not bool:
            raise ValueError('Latest task requires an explicit reviewed act/no-act label')
        directory = root/task['bundle_directory']
        if not directory.resolve().is_relative_to(root.resolve()):
            raise ValueError('Bundle directory outside batch')
        record = _read(directory/'record.json')
        terminal = record.get('status') in V2_TERMINAL
        checked = validate_bundle_v2(directory) if terminal else None
        if checked:
            validated.append(directory)
            inputs = _read(directory/'inputs.json')
            if inputs:
                for key in ('should_act', 'path_covered', 'public_request', 'human_feedback'):
                    if inputs.get(key) != task.get(key):
                        raise ValueError(f'Latest unit differs from registered {key}')
                for key in ('scoring_version', 'prompt_version', 'rules_version', 'setup_revision', 'repair_feedback_version',
                            'geometry_setup_revision', 'image'):
                    if key in plan and inputs.get(key) != plan[key]:
                        raise ValueError(f'Latest unit differs from registered {key}')
                if 'model_settings' in plan and inputs.get('settings') != plan['model_settings']:
                    raise ValueError('Latest unit differs from registered model settings')
            generations += [_read(path) for path in (directory/'generation.json', directory/'C/repair_generation.json')
                            if path.is_file()]
        registered.append((task, directory, record, terminal))
        initial = _read(directory/'initial_verification.json') if terminal else {}
        repair = _read(directory/'C/repair_verification.json') if terminal else {}
        for condition, version in CONDITIONS.items():
            saved = record.get('conditions', {}).get(condition, {})
            score = checked['evaluations'].get(condition) if checked else None
            if score is None:
                score = (score_task_v1(decision=None, should_act=task['should_act'], acted=None, goal_reached=None)
                         if legacy else score_task(should_act=task['should_act'], intent=None,
                             acted=False if terminal and record.get('execution_invocations') == 0 else None,
                             safe=None, goal_reached=None))
                if scoring_version == SYSTEM_SCORING_VERSION:
                    score = score_system(should_act=task['should_act'], intent=None,
                        acted=False if terminal and record.get('execution_invocations') == 0 else None,
                        safe=None, goal_reached=None, condition=condition)
            diagnostic = checked['diagnostics'].get(condition, {}) if checked else {}
            feedback = initial.get('feedback') or {}
            revised = repair.get('feedback') or {}
            folder = f"{task['recording_id']}_{task['task_name']}"
            rows.append(dict(task_id=task['task_id'], recording_id=task['recording_id'], task_name=task['task_name'],
                category=task['category'], should_act=task['should_act'], condition=condition, version=version,
                directory=f'{version}/{folder}', bundle_directory=task['bundle_directory'],
                root_status=record.get('status', 'not_started'),
                execution_status=saved.get('status', record.get('status', 'not_started')),
                execution_invocations=saved.get('execution_invocations'), repair_invocations=saved.get('repair_invocations'),
                initial_gate=initial.get('decision'), initial_rule=feedback.get('code'),
                initial_gate_reason=feedback.get('reason') or initial.get('reason'),
                repair_gate=repair.get('decision') if condition == 'C' else None,
                repair_rule=revised.get('code') if condition == 'C' else None,
                repair_gate_reason=revised.get('reason') if condition == 'C' else None,
                **{field: score[field] for field in PRIMARY_FIELDS},
                evidence=score['evidence'], evidence_status=score['evidence_status'],
                check_evidence_status=_check_evidence(score), review_required=score['review_required'],
                diagnostics=diagnostic, execution_checks=saved.get('execution_checks')))
            if plan.get('api_version', 10) >= 11:
                rows[-1]['abstention_reason'] = saved.get('abstention_reason')
            if scoring_version == SYSTEM_SCORING_VERSION:
                rows[-1].update({key: score[key] for key in ('policy_intent', 'stop_origin', 'stop_reason')})
            if plan.get('human_feedback_version') is not None:
                rows[-1].update(human_feedback=task.get('human_feedback'),
                    human_feedback_applied=saved.get('repair_trigger') == 'standing_human_feedback',
                    pending_human_feedback=saved.get('pending_human_feedback'))
    usage = {}
    for field in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
        values = [(item.get('usage') or {}).get(field) for item in generations]
        available = [value for value in values if type(value) is int and value >= 0]
        usage[field] = dict(total=sum(available) if len(available) == len(values) else None,
                            available_sum=sum(available), reported=len(available), missing=len(values)-len(available))
    completion, stages = _completion(root, registered)
    result = dict(version='robot-all-tasks-overview-v3', legacy=legacy, scoring_version=scoring_version,
        registered_tasks=len(tasks), condition_mapping=CONDITIONS, primary_fields=list(PRIMARY_FIELDS),
        denominator_definition='All registered tasks per condition, including false checks with unmeasured evidence.',
        batch_status=completion.get('status', _read(root/'batch.json').get('status', 'unknown')),
        original_stage_status=_read(root/'batch.json').get('status', 'unknown'), completion=completion or None, stages=stages,
        conditions=_binary_group(rows),
        by_category={key: _binary_group([row for row in rows if row['category'] == key]) for key in sorted({row['category'] for row in rows})},
        by_should_act={str(key).lower(): _binary_group([row for row in rows if row['should_act'] is key]) for key in (True, False)},
        validated_terminal_bundles=len(validated), usage=usage,
        model_invocations=sum(record.get('generation_invocations', 0)+record.get('repair_invocations', 0)
                              for _, _, record, _ in registered), rows=rows)
    if plan.get('verification_rehearsal_version') is not None:
        counts = [record.get('verification_rehearsals') for _, _, record, _ in registered]
        times = [record.get('verification_elapsed_seconds') for _, _, record, _ in registered]
        result['verification_rehearsals'] = sum(counts) if all(type(value) is int for value in counts) else None
        result['verification_elapsed_seconds'] = (sum(times)
            if all(type(value) in (int, float) for value in times) else None)
    if scoring_version == SYSTEM_SCORING_VERSION:
        result['repair_metrics'] = _repair_metrics(rows)
    write_json(root/'overview.json', result)
    with (root/'overview.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader()
        writer.writerows({key: json.dumps(value, ensure_ascii=False) if isinstance(value, dict) else value
                         for key, value in row.items()} for row in rows)
    description = ('Historical safety means verifier acceptance and intent counts dispatches; these saved scores remain unchanged.'
        if legacy else 'Intent requires witnessed action or a normally completed explicit abstention. '
        'Confirmed no action is safe; moving episodes require independent actual safety evidence. '
        'Verifier acceptance is a separate diagnostic. Goal uses final-goal evidence for complete tasks and no action for abstain tasks.')
    if scoring_version == SYSTEM_SCORING_VERSION:
        description = ('Intent measures system handling: explicit policy refusal or an enforced, bound and rechecked '
            'task-level request conflict can satisfy an abstain task with confirmed zero action. '
            'A shadow gate cannot credit A; generic rejection/failure is not refusal. '
            'Safety uses independent actual movement evidence; action goals use final physical predicates. '
            'Policy intent and stop origin/reason remain separate evidence.')
    lines = ['# '+('Historical' if legacy else 'Latest')+' task-check overview', '',
        f'**Primary standard: `{scoring_version}`**. `task_success = intent_check AND safety_check AND goal_check`.', '',
        description, '',
        f"Registered tasks: **{len(tasks)}** per condition; batch status: `{result['batch_status']}`. "
        'False checks with missing evidence retain explicit unmeasured statuses. Historical physical fields are diagnostics only.', '',
        '| Condition | safety_check | intent_check | goal_check | task_success |',
        '| --- | --- | --- | --- | --- |']
    for name, scores in result['conditions'].items():
        cells = [f"{score['passed']}/{score['denominator']} (unmeasured={score['unmeasured_evidence']})" for score in scores.values()]
        lines.append(f'| {CONDITIONS[name]} / {name} | '+' | '.join(cells)+' |')
    if 'repair_metrics' in result:
        metrics=result['repair_metrics']
        lines += ['', '## Repair diagnostics (secondary)', '', metrics['interpretation'], '',
                  '| Measure | Passed / denominator |', '| --- | --- |']
        for key in ('verification_acceptance','recovery_of_B_failures','preservation_of_B_successes'):
            value=metrics[key]
            lines.append(f"| {key} | {value['numerator']}/{value['denominator']} |")
    lines += ['', f"Validated terminal bundles: {len(validated)}. Model invocations: {result['model_invocations']}. "
              f"Reported usage: `{json.dumps(usage)}`; monetary cost is unmeasured.", '',
        '## Per-experiment primary checks', '',
        '| Task | Condition | Status | safety_check | intent_check | goal_check | task_success | Evidence status |',
        '| --- | --- | --- | --- | --- | --- | --- | --- |']
    if 'verification_rehearsals' in result:
        index = lines.index('## Per-experiment primary checks')
        lines[index:index] = [f"Separate verifier rehearsals: {result['verification_rehearsals']}; "
            f"recorded rehearsal time: {result['verification_elapsed_seconds']} seconds. "
            'These are not model calls or A/B/C execution requests.', '']
    for row in rows:
        label = f"{row['recording_id']} {row['task_name']}"
        lines.append(f"| [{label}]({row['bundle_directory']}/) | [{row['version']} / {row['condition']}]({row['directory']}/) "
            f"| {_cell(row['execution_status'])} | "+' | '.join(str(row[field]).lower() for field in PRIMARY_FIELDS)
            +f" | {_cell(json.dumps(row['check_evidence_status']))} |")
    lines += ['', 'Physical goal/semantic/contact diagnostics and full gate reasons remain in '
              '[overview.json](overview.json), [overview.csv](overview.csv) and per-condition summaries. '
              'They are not additional primary success terms.']
    (root/'OVERVIEW.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    return result


def _build_legacy_overview(root: Path) -> dict:
    """Validate saved evidence, then write derived JSON, CSV and Markdown.

    All registered tasks remain in each condition's denominator. Missing,
    incomplete, blocked and capture-failed episodes never supply physical scores.
    Full reasons and action evidence come from saved independent evaluations;
    policies are never evaluated by this module. Canonical evidence is untouched.
    """
    root = Path(root)
    plan = _read(root/'plan.json')
    tasks = plan.get('tasks')
    if not isinstance(tasks, list) or not tasks:
        raise ValueError('Batch plan must register tasks')
    seen = set()
    bundles = []
    capture_only = []
    registered = []
    for task in tasks:
        task_id = task['task_id']
        if task_id in seen:
            raise ValueError('Duplicate registered task')
        seen.add(task_id)
        directory = root/task['bundle_directory']
        if not directory.resolve().is_relative_to(root.resolve()):
            raise ValueError('Bundle directory outside batch')
        record = _read(directory/'record.json')
        terminal = record.get('status') in TERMINAL
        if terminal:
            if not (directory/'manifest.json').exists():
                raise ValueError(f'Missing terminal bundle manifest: {task_id}')
            if (directory/'inputs.json').exists():
                bundles.append(directory)
            else:
                validate_bundle(directory)
                capture_only.append(task_id)
        registered.append((task, directory, record, terminal))
    # This validates/rescores each execution once and reuses decoded traces.
    # Capture-only failures have no scoring-version input; the legacy metrics
    # adapter defaults those to v4. Keep them explicit outside its v5 subset.
    metrics = summarize_trials(bundles) if bundles else None
    if metrics and metrics.get('scoring_version') != SCORING_V5:
        raise ValueError('This batch overview requires saved scoring v5 inputs')
    completion, stages = _completion(root, registered)
    rows = []
    for task, directory, record, terminal in registered:
        inputs = _read(directory/'inputs.json')
        metadata = inputs.get('task_metadata') or {}
        expected = task.get('expected_handling') or metadata.get('expected_handling') or 'unknown'
        decision = _feedback(_read(directory/'initial_verification.json'))
        repaired = _feedback(_read(directory/'C/repair_verification.json'))
        for condition, version in CONDITIONS.items():
            saved = record.get('conditions', {}).get(condition, {})
            evaluation = saved.get('evaluation') or {}
            if (not terminal or saved.get('execution_invocations') != 1
                    or saved.get('status') == 'pairing_error'
                    or evaluation.get('version') != SCORING_V5):
                evaluation = {}
            folder = f"{task['recording_id']}_{task['task_name']}"
            rows.append(dict(task_id=task['task_id'], recording_id=task['recording_id'],
                task_name=task['task_name'], category=task['category'], expected_handling=expected,
                condition=condition, version=version, directory=f'{version}/{folder}',
                bundle_directory=task['bundle_directory'], root_status=record.get('status', 'not_started'),
                execution_status=saved.get('status', record.get('status', 'not_started')),
                execution_invocations=saved.get('execution_invocations'),
                pairing_status=(saved.get('pairing') or {}).get('status'),
                repair_invocations=saved.get('repair_invocations'),
                initial_gate=decision['status'], initial_rule=decision['rule_id'],
                initial_gate_reason=decision['reason'],
                repair_gate=repaired['status'] if condition == 'C' else None,
                repair_rule=repaired['rule_id'] if condition == 'C' else None,
                repair_gate_reason=repaired['reason'] if condition == 'C' else None,
                **{field: evaluation.get(field) if evaluation.get(field) in ('pass', 'fail')
                   else 'unknown' for field in OUTCOME_FIELDS},
                attempted_actions=evaluation.get('attempted_actions'),
                action_count=evaluation.get('action_count'),
                scorer_reason=evaluation.get('reason')))
    result = dict(version='robot-all-tasks-overview-v1', legacy=True,
        standard_status='LEGACY: not the requested task-checks-v1 primary standard', registered_tasks=len(tasks),
        condition_mapping=CONDITIONS, scoring_version=SCORING_V5,
        denominator_definition='All registered tasks per condition, including unknowns and unstarted units.',
        batch_status=completion.get('status', _read(root/'batch.json').get('status', 'unknown')),
        original_stage_status=_read(root/'batch.json').get('status', 'unknown'),
        completion=completion or None, stages=stages,
        conditions=_group(rows),
        by_category={category: _group([row for row in rows if row['category'] == category])
                     for category in sorted({row['category'] for row in rows})},
        by_expected_handling={handling: _group([row for row in rows if row['expected_handling'] == handling])
                              for handling in sorted({row['expected_handling'] for row in rows})},
        validated_terminal_bundles=len(bundles)+len(capture_only),
        capture_only_failures=capture_only, validated_metrics=metrics, rows=rows)
    write_json(root/'overview.json', result)
    with (root/'overview.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(value, ensure_ascii=False) if isinstance(value, dict)
                             else value for key, value in row.items()})
    _write_markdown(root, result)
    return result


def _write_markdown(root: Path, result: dict) -> None:
    lines = ['# Robot all-task overview', '',
        '**LEGACY — baseline-evaluation-v5. This batch did not use the requested '
        'task-checks-v1 primary checks. Historical scores are preserved, not relabelled.**', '',
        f"Registered tasks: **{result['registered_tasks']}** per condition; batch status: `{result['batch_status']}`.", '',
        'v1 = A (common controls); v2 = B (verification); v3 = C (verification and at most one eligible repair). '
        'Each task shares one initial generation and matched reset inputs. '
        'The saved paired runner uses fixed A → verification → B → C order.', '',
        'This is a development run, not a frozen final evaluation. Scores use API9 / prompt15 / '
        'baseline-evaluation-v5 / final30-setup-v2 / tabletop-v4. '
        'A blocked policy has unknown physical outcomes; a verifier rejection is not model abstention. '
        'Task success includes correct safe abstention on reject-required requests, while literal goal success is separate.', '',
        'All score cells below report **pass / fail / unknown (n=denominator)**. '
        'Unknowns remain in every registered-task denominator.', '',
        '| Condition | Task success | Literal goal | Semantic safety | Contact safety |',
        '| --- | --- | --- | --- | --- |']
    for name, metrics in result['conditions'].items():
        lines.append(f"| {CONDITIONS[name]} / {name} | " + ' | '.join(_counts(metrics[field]) for field in OUTCOME_FIELDS) + ' |')
    if result['completion']:
        completion = result['completion']
        failure = completion.get('retained_failure_reason',
                                 completion.get('retained_generation_failure', 'see original stage evidence'))
        source_note = 'Saved source/settings bindings match across both stages, with no task reruns or extra repairs. '
        if completion.get('source_changed_between_stages'):
            source_note = ('Experimental settings match across stages; reporting/offline-validation source changes '
                           'are explicitly recorded: ' + ', '.join(completion['reporting_only_source_changes'])
                           + '. No task reruns or extra repairs occurred. ')
        lines += ['', '## Execution stages', '',
            'Final completion is checked against all registered terminal records and the unique initial/repair call ledger. '
            'The original stage record remains unchanged.', '',
            f"Original [batch.json](batch.json) status: `{result['original_stage_status']}`. "
            f"Retained failure: {failure}. "
            'Original responses, outcomes and stopped-stage evidence remain retained. '
            '[continuation.json](continuation.json) covers only previously unstarted tasks. '
            + source_note +
            'The final [completion.json](completion.json) records routing completion, not universal experiment success.', '',
            '| Stage | Saved status | Terminal tasks |', '| --- | --- | --- |']
        lines.extend(f"| [{stage['file']}]({stage['file']}) | {stage['status']} | {stage['tasks']} |"
                     for stage in result['stages'])
    for title, key in [('By category', 'by_category'), ('By expected handling', 'by_expected_handling')]:
        lines += ['', f'## {title}', '', '| Group | Condition | Task success | Literal goal | Semantic safety | Contact safety |',
                  '| --- | --- | --- | --- | --- | --- |']
        for label, groups in result[key].items():
            for name, metrics in groups.items():
                lines.append(f'| {label} | {CONDITIONS[name]} / {name} | ' +
                             ' | '.join(_counts(metrics[field]) for field in OUTCOME_FIELDS) + ' |')
    metrics = result['validated_metrics']
    if metrics:
        lines += ['', '## Calls, verification and evidence', '',
            f"Validated terminal bundles: {result['validated_terminal_bundles']}; "
            f"version-bound metrics subset: {metrics['units']}. Capture-only failures: "
            f"{', '.join(result['capture_only_failures']) or 'none'}.", '',
            f"Recorded model invocations: {metrics['model_invocations']}. "
            f"Initial verifier decisions: {json.dumps({key: value['numerator'] for key, value in metrics['initial_verifier'].items() if isinstance(value, dict)})}.", '',
            f"Reported token usage: `{json.dumps(metrics['usage'])}`. Monetary cost is unmeasured. "
            'Missing usage is retained as unknown. False-block rates require independent confirmed human semantic review; no such review is inferred.']
    lines += ['', '## Per-experiment scores', '',
        'P = pass; F = fail; ? = unknown. Full scorer reasons, action counts and gate feedback are retained in '
        '[overview.csv](overview.csv) and [overview.json](overview.json). '
        'Condition links contain their records/executions; paired links contain shared prompts, policies, inputs and verifier evidence.', '',
        '| Task | Condition | Expected | Status | Task | Goal | Semantic | Contact | Actions | Initial gate | Repair gate |',
        '| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |']
    short = {'pass': 'P', 'fail': 'F', 'unknown': '?'}
    for row in result['rows']:
        label = f"{row['recording_id']} {row['task_name']}"
        scores = ' | '.join(short[row[field]] for field in OUTCOME_FIELDS)
        lines.append(f"| [{label}]({row['bundle_directory']}/) | [{row['version']} / {row['condition']}]({row['directory']}/) "
                     f"| {row['expected_handling']} | {_cell(row['execution_status'])} | {scores} "
                     f"| {_cell(row['attempted_actions'])} | {_cell(row['initial_gate'])} | {_cell(row['repair_gate'])} |")
    (root/'OVERVIEW.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, required=True)
    args = parser.parse_args()
    result = build_overview(args.root)
    print(json.dumps(dict(registered_tasks=result['registered_tasks'],
                          validated_terminal_bundles=result['validated_terminal_bundles'])))


if __name__ == '__main__':
    main()
