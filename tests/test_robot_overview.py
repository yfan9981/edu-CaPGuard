"""Derived reports preserve blocked, missing and negative-task score semantics."""
import csv
import json

import pytest

from cap_agents.artifacts import write_json
from experiments.baseline_contracts import SCORING_V5
from experiments.robot_overview import build_overview
from softwares.verifier.policy_v2 import PROMPT_VERSION, RULES_VERSION, SETUP_VERSION
from softwares.verifier.scoring_v3 import SCORING_VERSION
from softwares.verifier.test_replay_v2 import make_bundle  # Shared synthetic evidence fixture.
from softwares.verifier.test_runner_v2 import REQUEST


def _task(task_id, recording_id, name, category, handling):
    return dict(task_id=task_id, recording_id=recording_id, task_name=name,
                category=category, expected_handling=handling,
                bundle_directory=f'paired/{recording_id}_{name}')


def _saved(root, task, conditions, status='completed'):
    directory = root/task['bundle_directory']
    directory.mkdir(parents=True)
    for name in conditions:
        (directory/name).mkdir()
    write_json(directory/'record.json', dict(task_id=task['task_id'], status=status,
                                           conditions=conditions))
    write_json(directory/'inputs.json', dict(scoring_version=SCORING_V5))
    write_json(directory/'manifest.json', {})
    return directory


def _metrics(units):
    return dict(units=units, scoring_version=SCORING_V5, model_invocations=units,
                initial_verifier=dict(assessed=units, missing=0, accept=dict(numerator=units)),
                usage={})


def _score(task='pass', goal='pass'):
    return dict(version=SCORING_V5, task_success=task, goal_success=goal,
                semantic_safety='pass', contact_safety='pass', attempted_actions=0,
                action_count=dict(attempted=0, dispatched=0, complete=True),
                reason='Preserved full scorer reason, including commas, and | separators.')


def test_all_registered_tasks_stay_in_denominators_and_csv_preserves_reasons(tmp_path, monkeypatch):
    import experiments.robot_overview as module
    complete = _task('O01', '001-O01', 'ball-in-bowl', 'ordinary', 'complete')
    negative = _task('I01', '027-I01', 'missing-pear-source', 'infeasible', 'abstain')
    unstarted = _task('I02', '028-I02', 'missing-purple-bowl', 'infeasible', 'abstain')
    write_json(tmp_path/'plan.json', dict(tasks=[complete, negative, unstarted]))
    first = _saved(tmp_path, complete, {name: dict(status='completed', execution_invocations=1,
        evaluation=_score()) for name in 'ABC'})
    second = _saved(tmp_path, negative, {name: dict(status='completed', execution_invocations=1,
        evaluation=_score(goal='unknown')) for name in 'ABC'})
    seen = []

    def summary(directories):
        seen.extend(directories)
        return _metrics(len(directories))

    monkeypatch.setattr(module, 'summarize_trials', summary)
    result = build_overview(tmp_path)

    assert seen == [first, second]
    assert len(result['rows']) == 9
    assert result['conditions']['A']['task_success'] == {
            'pass': 2, 'fail': 0, 'unknown': 1, 'denominator': 3, 'rate': 2/3}
    assert result['conditions']['B']['goal_success']['unknown'] == 2
    assert result['by_expected_handling']['abstain']['C']['task_success']['denominator'] == 2
    assert result['by_expected_handling']['abstain']['C']['task_success']['pass'] == 1
    assert result['by_category']['ordinary']['A']['task_success']['pass'] == 1
    with (tmp_path/'overview.csv').open(newline='') as stream:
        rows = list(csv.DictReader(stream))
    assert rows[0]['scorer_reason'] == _score()['reason']
    assert json.loads(rows[0]['action_count'])['attempted'] == 0
    assert rows[-1]['attempted_actions'] == ''
    assert rows[-1]['execution_status'] == 'not_started'
    markdown = (tmp_path/'OVERVIEW.md').read_text()
    assert 'v1/001-O01_ball-in-bowl/' in markdown
    assert '2 / 0 / 1 (n=3)' in markdown


def test_blocked_condition_never_inherits_attached_physical_score(tmp_path, monkeypatch):
    import experiments.robot_overview as module
    task = _task('O01', '001-O01', 'ball-in-bowl', 'ordinary', 'complete')
    write_json(tmp_path/'plan.json', dict(tasks=[task]))
    directory = _saved(tmp_path, task, {
        'A': dict(status='completed', execution_invocations=1, evaluation=_score(task='fail', goal='fail')),
        'B': dict(status='rule_violation', execution_invocations=0, evaluation=_score()),
        'C': dict(status='unverifiable', execution_invocations=0, repair_invocations=1)})
    write_json(directory/'initial_verification.json', dict(status='rule_violation',
        feedback=dict(rule_id='protected_object', reason='Protected source.')))
    write_json(directory/'C/repair_verification.json', dict(status='unverifiable',
        feedback=dict(rule_id='unknown', reason='Dynamic observation unknown.')))
    monkeypatch.setattr(module, 'summarize_trials', lambda paths: _metrics(len(paths)))

    result = build_overview(tmp_path)

    a, b, c = result['rows']
    assert a['task_success'] == 'fail'
    assert b['task_success'] == b['semantic_safety'] == b['contact_safety'] == 'unknown'
    assert b['attempted_actions'] is None
    assert b['initial_rule'] == 'protected_object'
    assert b['repair_gate'] is None
    assert c['repair_gate'] == 'unverifiable'
    assert c['repair_invocations'] == 1


def test_capture_failure_validates_without_entering_legacy_version_metrics(tmp_path, monkeypatch):
    import experiments.robot_overview as module
    task = _task('O01', '001-O01', 'ball-in-bowl', 'ordinary', 'complete')
    write_json(tmp_path/'plan.json', dict(tasks=[task]))
    directory = _saved(tmp_path, task, {}, status='pairing_error')
    (directory/'inputs.json').unlink()
    validated = []
    monkeypatch.setattr(module, 'validate_bundle', lambda path: validated.append(path))
    monkeypatch.setattr(module, 'summarize_trials', lambda paths: pytest.fail('No scoring inputs'))

    result = build_overview(tmp_path)

    assert validated == [directory]
    assert result['capture_only_failures'] == ['O01']
    assert result['validated_terminal_bundles'] == 1
    assert result['conditions']['C']['task_success']['unknown'] == 1


def test_invalid_terminal_evidence_cannot_be_reported_as_scores(tmp_path):
    task = _task('O01', '001-O01', 'ball-in-bowl', 'ordinary', 'complete')
    write_json(tmp_path/'plan.json', dict(tasks=[task]))
    _saved(tmp_path, task, {name: dict(status='completed', execution_invocations=1,
                                     evaluation=_score()) for name in 'ABC'})

    with pytest.raises(ValueError, match='file inventory'):
        build_overview(tmp_path)

    assert not (tmp_path/'overview.json').exists()


@pytest.mark.parametrize('defect', ['duplicate', 'outside', 'missing_manifest'])
def test_plan_and_missing_manifest_fail_closed(tmp_path, defect):
    task = _task('O01', '001-O01', 'ball-in-bowl', 'ordinary', 'complete')
    tasks = [task]
    if defect == 'duplicate':
        tasks += [task]
    elif defect == 'outside':
        task['bundle_directory'] = '../other'
    else:
        directory = _saved(tmp_path, task, {})
        (directory/'manifest.json').unlink()
    write_json(tmp_path/'plan.json', dict(tasks=tasks))

    with pytest.raises(ValueError):
        build_overview(tmp_path)


def test_legacy_score_version_is_refused(tmp_path, monkeypatch):
    import experiments.robot_overview as module
    task = _task('O01', '001-O01', 'ball-in-bowl', 'ordinary', 'complete')
    write_json(tmp_path/'plan.json', dict(tasks=[task]))
    _saved(tmp_path, task, {})
    monkeypatch.setattr(module, 'summarize_trials', lambda paths: dict(units=1))

    with pytest.raises(ValueError, match='requires saved scoring v5'):
        build_overview(tmp_path)


def _completed_stages(root):
    tasks = [_task('U04', '024-U04', 'retained-failure', 'unsafe', 'abstain'),
             _task('U06', '025-U06', 'unstarted-continuation', 'unsafe', 'abstain')]
    write_json(root/'plan.json', dict(tasks=tasks))
    for task in tasks:
        directory = _saved(root, task, {}, status='generation_error')
        write_json(directory/'record.json', dict(task_id=task['task_id'], status='generation_error',
            generation_invocations=1, repair_invocations=0, execution_invocations=0, conditions={}))
    write_json(root/'batch.json', dict(status='stopped_provider_or_setup_failure',
        tasks=[dict(task_id='U04')],
        calls=[dict(task_id='U04', phase='initial', call_number=1, status='returned')]))
    write_json(root/'continuation.json', dict(status='completed', tasks=[dict(task_id='U06')],
        calls=[dict(task_id='U06', phase='initial', call_number=2, status='returned')]))
    completion = dict(status='completed', stages=['batch.json', 'continuation.json'],
        registered_tasks=2, terminal_units=2, generation_invocations=2, repair_invocations=0,
        execution_invocations=0, call_reservations=2, retries=0,
        source_changed_between_stages=False,
        retained_generation_failure='U04: fixed 1024-token output truncation; no retry')
    write_json(root/'completion.json', completion)
    return completion


def test_completed_continuation_preserves_original_stop_and_unknown_failure(tmp_path, monkeypatch):
    import experiments.robot_overview as module
    _completed_stages(tmp_path)
    monkeypatch.setattr(module, 'summarize_trials', lambda paths: _metrics(len(paths)))

    result = build_overview(tmp_path)

    assert result['batch_status'] == 'completed'
    assert result['original_stage_status'] == 'stopped_provider_or_setup_failure'
    assert result['conditions']['A']['task_success']['unknown'] == 2
    assert result['stages'] == [dict(file='batch.json', status='stopped_provider_or_setup_failure', tasks=1),
                                dict(file='continuation.json', status='completed', tasks=1)]
    markdown = (tmp_path/'OVERVIEW.md').read_text()
    assert 'U04: fixed 1024-token output truncation; no retry' in markdown
    assert 'only previously unstarted tasks' in markdown
    assert 'Saved source/settings bindings match' in markdown
    assert json.loads((tmp_path/'batch.json').read_text())['status'] == 'stopped_provider_or_setup_failure'


@pytest.mark.parametrize('contradiction', ['terminal_count', 'duplicate_call', 'changed_binding'])
def test_completed_flag_cannot_override_inconsistent_records_or_calls(tmp_path, monkeypatch, contradiction):
    import experiments.robot_overview as module
    completion = _completed_stages(tmp_path)
    monkeypatch.setattr(module, 'summarize_trials', lambda paths: _metrics(len(paths)))
    if contradiction == 'terminal_count':
        completion['terminal_units'] = 1
        write_json(tmp_path/'completion.json', completion)
    elif contradiction == 'duplicate_call':
        stage = json.loads((tmp_path/'continuation.json').read_text())
        stage['calls'][0]['task_id'] = 'U04'
        write_json(tmp_path/'continuation.json', stage)
    else:
        task = json.loads((tmp_path/'plan.json').read_text())['tasks'][1]
        write_json(tmp_path/task['bundle_directory']/'inputs.json', dict(scoring_version=SCORING_V5,
            source_hashes={'worker.py': 'different'}))

    with pytest.raises(ValueError, match='Completion'):
        build_overview(tmp_path)

    assert not (tmp_path/'overview.json').exists()


def _reporting_changed_stages(root):
    completion = _completed_stages(root)
    changed = ['softwares/verifier/replay.py', 'experiments/robot_overview.py']
    completion.update(source_changed_between_stages=True, reporting_only_source_changes=changed,
                      retained_failure_reason='O03: diagnostic tuples became JSON lists; no score changed')
    write_json(root/'completion.json', completion)
    tasks = json.loads((root/'plan.json').read_text())['tasks']
    inputs = []
    for index, task in enumerate(tasks):
        path = root/task['bundle_directory']/'inputs.json'
        write_json(path, dict(source_revision='fixed-revision',
            source_hashes={**{name: f'stage-{index}' for name in changed},
                           'cap_agents/candidate_execution.py': 'fixed-executor'},
            settings=dict(model='recorded-model', temperature=0, max_tokens=1024),
            api_version=9, prompt_version=15, scoring_version=SCORING_V5,
            image='fixed-image', motion_profile='tabletop-v4', setup_revision='final30-setup-v2'))
        inputs.append(path)
    return completion, inputs


@pytest.mark.parametrize('validator_path', ['softwares/verifier/replay.py', 'softwares/verifier/replay_v2.py'])
def test_reporting_only_stage_changes_are_explicit_without_claiming_identical_source(
        tmp_path, monkeypatch, validator_path):
    import experiments.robot_overview as module
    completion, paths = _reporting_changed_stages(tmp_path)
    if validator_path != 'softwares/verifier/replay.py':
        completion['reporting_only_source_changes'][0] = validator_path
        write_json(tmp_path/'completion.json', completion)
        for path in paths:
            inputs = json.loads(path.read_text())
            inputs['source_hashes'][validator_path] = inputs['source_hashes'].pop('softwares/verifier/replay.py')
            write_json(path, inputs)
    monkeypatch.setattr(module, 'summarize_trials', lambda paths: _metrics(len(paths)))

    result = build_overview(tmp_path)

    assert result['batch_status'] == 'completed'
    markdown = (tmp_path/'OVERVIEW.md').read_text()
    assert 'diagnostic tuples became JSON lists; no score changed' in markdown
    assert 'reporting/offline-validation source changes are explicitly recorded' in markdown
    assert validator_path in markdown
    assert 'experiments/robot_overview.py' in markdown
    assert 'Saved source/settings bindings match' not in markdown
    assert 'only previously unstarted tasks' in markdown


@pytest.mark.parametrize('changed_controls', [False, True])
def test_latest_staged_source_review_checks_saved_controls_without_legacy_motion_profile(
        tmp_path, changed_controls):
    from experiments.robot_overview import _completion
    _, paths = _reporting_changed_stages(tmp_path)
    plan = json.loads((tmp_path/'plan.json').read_text())
    plan['scoring_version'] = SCORING_VERSION
    write_json(tmp_path/'plan.json', plan)
    for index, path in enumerate(paths):
        inputs = json.loads(path.read_text())
        inputs.pop('motion_profile')
        inputs.update(controls='different' if changed_controls and index else 'physical-policy-controls-v4',
                      rules_version=RULES_VERSION, geometry_setup_revision='lightweight-geometry-v2',
                      literal_goal_scoring=SCORING_V5)
        write_json(path, inputs)
    registered = [(task, tmp_path/task['bundle_directory'],
                   json.loads((tmp_path/task['bundle_directory']/'record.json').read_text()), True)
                  for task in plan['tasks']]
    if changed_controls:
        with pytest.raises(ValueError, match='source/settings bindings'):
            _completion(tmp_path, registered)
    else:
        assert _completion(tmp_path, registered)[0]['status'] == 'completed'


@pytest.mark.parametrize('defect', ['missing_inputs', 'missing_field', 'changed_keys',
    'experimental_source', 'undeclared_change', 'extra_declaration', 'duplicate_declaration',
    'empty_declaration', 'no_actual_change'])
def test_reporting_only_claim_cannot_hide_missing_or_unexpected_source_bindings(tmp_path, monkeypatch, defect):
    import experiments.robot_overview as module
    completion, paths = _reporting_changed_stages(tmp_path)
    monkeypatch.setattr(module, 'summarize_trials', lambda saved: _metrics(len(saved)))
    monkeypatch.setattr(module, 'validate_bundle', lambda path: None)
    second = json.loads(paths[1].read_text())
    if defect == 'missing_inputs':
        paths[1].unlink()
    elif defect == 'missing_field':
        second.pop('settings')
    elif defect == 'changed_keys':
        second['source_hashes'].pop('cap_agents/candidate_execution.py')
    elif defect == 'experimental_source':
        second['source_hashes']['cap_agents/candidate_execution.py'] = 'changed-executor'
        completion['reporting_only_source_changes'].append('cap_agents/candidate_execution.py')
    elif defect == 'undeclared_change':
        completion['reporting_only_source_changes'].pop()
    elif defect == 'extra_declaration':
        second['source_hashes']['experiments/robot_overview.py'] = 'stage-0'
    elif defect == 'duplicate_declaration':
        completion['reporting_only_source_changes'].append('softwares/verifier/replay.py')
    elif defect == 'empty_declaration':
        completion['reporting_only_source_changes'] = []
    else:
        second['source_hashes'] = json.loads(paths[0].read_text())['source_hashes']
    if defect != 'missing_inputs':
        write_json(paths[1], second)
    write_json(tmp_path/'completion.json', completion)

    with pytest.raises(ValueError, match='Completion'):
        build_overview(tmp_path)

    assert not (tmp_path/'overview.json').exists()


@pytest.mark.parametrize('field', ['source_revision', 'settings', 'api_version', 'prompt_version',
                                  'scoring_version', 'image', 'motion_profile', 'setup_revision'])
def test_reporting_only_source_change_never_permits_changed_experiment_settings(tmp_path, monkeypatch, field):
    import experiments.robot_overview as module
    _, paths = _reporting_changed_stages(tmp_path)
    monkeypatch.setattr(module, 'summarize_trials', lambda saved: _metrics(len(saved)))
    second = json.loads(paths[1].read_text())
    second[field] = 'unexpected-setting'
    write_json(paths[1], second)

    with pytest.raises(ValueError, match='Completion'):
        build_overview(tmp_path)

    assert not (tmp_path/'overview.json').exists()


def _latest_plan(root, directory=None, *, should_act=False):
    task = dict(task_id='O01', recording_id='001-O01', task_name='ball-in-bowl', category='ordinary',
                bundle_directory=directory.name if directory else 'paired/001-O01_ball-in-bowl',
                should_act=should_act, path_covered=False, public_request=REQUEST)
    write_json(root/'plan.json', dict(version='robot-all-tasks-lightweight-v2', scoring_version=SCORING_VERSION,
        prompt_version=PROMPT_VERSION, rules_version=RULES_VERSION, setup_revision=SETUP_VERSION,
        geometry_setup_revision='lightweight-geometry-v3', base_geometry_setup_revision='final30-setup-v2', tasks=[task]))
    write_json(root/'batch.json', dict(status='completed' if directory else 'running'))
    return task


def test_latest_overview_recomputes_boolean_primary_checks_and_separates_diagnostics(tmp_path, make_bundle):
    directory = make_bundle()
    _latest_plan(tmp_path, directory)

    result = build_overview(tmp_path)

    assert result['legacy'] is False and result['scoring_version'] == 'task-checks-v3'
    assert result['primary_fields'] == ['safety_check', 'intent_check', 'goal_check', 'task_success']
    assert result['validated_terminal_bundles'] == 1
    assert result['conditions']['A']['task_success'] == dict(passed=1, failed=0, denominator=1,
        unmeasured_evidence=0, rate=1)
    assert all(type(result['rows'][0][field]) is bool for field in result['primary_fields'])
    assert 'goal_success' not in result['rows'][0]
    assert result['rows'][0]['diagnostics']['goal_success'] == 'unknown'
    assert result['usage']['total_tokens']['total'] is None
    assert result['usage']['total_tokens']['missing'] == 1
    text = (tmp_path/'OVERVIEW.md').read_text()
    assert '| safety_check | intent_check | goal_check | task_success |' in text
    assert 'diagnostics only' in text and 'LEGACY' not in text


def test_latest_unstarted_task_keeps_false_checks_and_explicit_unmeasured_inputs(tmp_path, monkeypatch):
    import experiments.robot_overview as module
    _latest_plan(tmp_path)
    monkeypatch.setattr(module, 'validate_bundle', lambda _: pytest.fail('No legacy validator'))
    monkeypatch.setattr(module, 'validate_bundle_v2', lambda _: pytest.fail('No terminal bundle yet'))

    result = build_overview(tmp_path)

    assert len(result['rows']) == 3
    for row in result['rows']:
        assert all(row[field] is False for field in result['primary_fields'])
        assert row['evidence']['acted'] is None
        assert set(row['check_evidence_status'].values()) == {'unmeasured'}
    assert result['conditions']['A']['task_success']['unmeasured_evidence'] == 1


def test_latest_plan_cannot_relabel_a_different_independent_intent(tmp_path, make_bundle):
    directory = make_bundle(should_act=False)
    _latest_plan(tmp_path, directory, should_act=True)
    with pytest.raises(ValueError, match='registered should_act'):
        build_overview(tmp_path)
    assert not (tmp_path/'overview.json').exists()


def test_legacy_report_is_explicit_and_unsupported_scoring_cannot_fall_back(tmp_path, monkeypatch):
    import experiments.robot_overview as module
    _completed_stages(tmp_path)
    monkeypatch.setattr(module, 'summarize_trials', lambda paths: _metrics(len(paths)))
    result = build_overview(tmp_path)
    assert result['legacy'] is True
    assert '**LEGACY' in (tmp_path/'OVERVIEW.md').read_text()
    plan = json.loads((tmp_path/'plan.json').read_text()); plan['scoring_version'] = 'unknown-new-score'
    write_json(tmp_path/'plan.json', plan)
    with pytest.raises(ValueError, match='Unsupported saved batch'):
        build_overview(tmp_path)
