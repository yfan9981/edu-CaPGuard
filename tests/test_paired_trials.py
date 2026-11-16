"""Three-round scheduling and denominators with synthetic saved evidence only."""
from copy import deepcopy
from dataclasses import asdict
import json

import pytest

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import FakeProvider, ModelSettings
from experiments import run_paired_trials as trials
from experiments.run_robot_all_tasks import load_task_pack


@pytest.fixture
def synthetic_rounds(monkeypatch):
    calls, views, saved = [], [], {}
    monkeypatch.setattr(trials, '_hashes', lambda: {'synthetic.py': 'fixed'})

    def batch(root, provider, settings, **options):
        number = len(calls)+1
        calls.append((root, settings, options))
        root.mkdir()
        parent = json.loads((root.parent/'plan.json').read_text())
        tasks = [dict(task, bundle_directory=f'paired/{task["recording_id"]}_{task["task_name"]}')
                 for task in parent['tasks']]
        write_json(root/'plan.json', dict(source_hashes=parent['source_hashes'],
            model_settings=asdict(settings), task_pack_sha256=parent['task_pack_sha256'],
            scoring_version=parent['scoring_version'], runner_version=parent['runner_version'],
            repair_protocol_version=parent['repair_protocol_version'],
            repetition_id=options['repetition_id'], tasks=tasks))
        rows = []
        for index, task in enumerate(tasks):
            provider([], settings)
            unit = root/task['bundle_directory']
            unit.mkdir(parents=True)
            (unit/'policy.py').write_text(f'# synthetic round {number}\n')
            for name in 'ABC':
                success = index != 0 or number == 1
                rows.append(dict(task_id=task['task_id'], task_name=task['task_name'],
                    should_act=task['should_act'], category=task['category'], condition=name,
                    execution_status='completed' if success else 'reject',
                    **{field: success for field in trials.PRIMARY_FIELDS},
                    check_evidence_status={field: 'provided' if success else 'unmeasured'
                                           for field in trials.PRIMARY_FIELDS}))
        saved[str(root)] = dict(rows=rows, batch_status='completed', conditions=trials._conditions(rows),
            model_invocations=30, verification_rehearsals=0, verification_elapsed_seconds=0.)
        return dict(status='completed', tasks=tasks, calls=[{}]*30)

    monkeypatch.setattr(trials, 'run_batch', batch)
    monkeypatch.setattr(trials, 'build_overview', lambda root: deepcopy(saved[str(root)]))
    monkeypatch.setattr(trials, 'build_views', lambda root, **options: views.append((root, options)))
    return calls, views, saved


def test_three_fresh_paired_rounds_keep_all_270_results_and_sampling_settings(tmp_path, synthetic_rounds):
    calls, views, _ = synthetic_rounds
    provider = FakeProvider()
    root = tmp_path/'trials'
    result = trials.run_trials(root, provider, ModelSettings(temperature=.7))
    plan = json.loads((root/'plan.json').read_text())
    assert result['status'] == 'completed'
    assert result['registered_condition_results'] == 270
    assert result['model_invocations'] == provider.calls == 90
    assert plan['budget']['maximum_total_calls'] == 180
    assert plan['budget']['maximum_execution_requests'] == 270
    assert plan['provider_seed'] is None and plan['condition_order'] == list('ABC')
    assert plan['scoring_version'] == 'task-checks-v3'
    assert plan['repair_protocol_version'] == 'initial-reject-only-v1'
    assert len({call[2]['repetition_id'] for call in calls}) == 3
    assert all(settings.temperature == .7 for _, settings, _ in calls)
    assert all(not options['use_standing_human_feedback'] and options['continue_after_length']
               for _, _, options in calls)
    assert len(views) == 3 and all(options == {'render_playbacks': False} for _, options in views)
    for name in 'ABC':
        assert result['conditions'][name]['task_success'] == dict(passed=88, denominator=90,
            rate=88/90, unmeasured_evidence=2)
        assert result['per_task'][0]['conditions'][name]['task_success']['passed'] == 1
    assert result['per_task'][0]['distinct_initial_policy_hashes'] == 3
    assert len((root/'overview.csv').read_text().splitlines()) == 271


def test_qwen_reuses_same_three_round_scheduling_and_current_protocol(tmp_path, synthetic_rounds):
    provider = FakeProvider()
    root = tmp_path/'qwen'
    result = trials.run_trials(root, provider, ModelSettings(model='qwen-flash', temperature=.7))
    plan = json.loads((root/'plan.json').read_text())
    assert result['status'] == 'completed' and provider.calls == 90
    assert plan['version'] == trials.QWEN_VERSION
    assert plan['scoring_version'] == 'task-checks-v3'
    assert plan['repair_protocol_version'] == 'initial-reject-only-v1'
    assert all(rd['repetition_id'].startswith(trials.QWEN_VERSION) for rd in plan['rounds'])
    assert '模型 qwen-flash' in (root/'OVERVIEW.md').read_text()


def test_failed_round_stops_new_calls_and_keeps_unstarted_round_in_denominator(
        tmp_path, monkeypatch, synthetic_rounds):
    calls, _, saved = synthetic_rounds
    original = trials.run_batch

    def stop(*args, **kwargs):
        result = original(*args, **kwargs)
        if len(calls) == 2:
            result['status'] = saved[str(args[0])]['batch_status'] = 'stopped_provider_or_setup_failure'
        return result

    monkeypatch.setattr(trials, 'run_batch', stop)
    root = tmp_path/'trials'
    provider = FakeProvider()
    result = trials.run_trials(root, provider, ModelSettings(temperature=.7))
    assert result['status'] == 'stopped_round_failure'
    assert provider.calls == 60 and not (root/'round_03').exists()
    assert len(result['rows']) == 270
    assert result['conditions']['C']['task_success']['denominator'] == 90
    assert result['conditions']['C']['task_success']['unmeasured_evidence'] == 31


def test_changed_source_stops_before_next_round_without_retry(tmp_path, monkeypatch, synthetic_rounds):
    calls, _, _ = synthetic_rounds
    monkeypatch.setattr(trials, '_hashes', lambda: {'synthetic.py': 'changed' if calls else 'fixed'})
    provider = FakeProvider()
    root = tmp_path/'trials'
    with pytest.raises(RuntimeError, match='Frozen trial sources'):
        trials.run_trials(root, provider, ModelSettings(temperature=.7))
    assert provider.calls == 30 and len(calls) == 1
    assert json.loads((root/'trials.json').read_text())['status'] == 'stopped_infrastructure_or_validation_failure'


@pytest.mark.parametrize('settings', [ModelSettings(), ModelSettings(model='another', temperature=.7)])
def test_unapproved_sampling_stops_before_output_or_calls(tmp_path, settings):
    provider = FakeProvider()
    root = tmp_path/'trials'
    with pytest.raises(ValueError, match='require deepseek-flash'):
        trials.run_trials(root, provider, settings)
    assert provider.calls == 0 and not root.exists()


def test_existing_destination_is_never_overwritten(tmp_path):
    root = tmp_path/'trials'
    root.mkdir()
    (root/'keep').write_text('original')
    provider = FakeProvider()
    with pytest.raises(FileExistsError):
        trials.run_trials(root, provider, ModelSettings(temperature=.7))
    assert provider.calls == 0 and (root/'keep').read_text() == 'original'


@pytest.mark.parametrize('field,value', [('model_settings', {'temperature': 0}),
                                       ('source_hashes', {'other': 'hash'}),
                                       ('repetition_id', 'another-round')])
def test_aggregate_refuses_mixed_round_bindings(tmp_path, synthetic_rounds, field, value):
    root = tmp_path/'trials'
    trials.run_trials(root, FakeProvider(), ModelSettings(temperature=.7))
    path = root/'round_02/plan.json'
    saved = json.loads(path.read_text())
    saved[field] = value
    write_json(path, saved)
    with pytest.raises(ValueError, match='Round'):
        trials.build_trials_overview(root)


def test_cli_requires_paid_flag_before_credentials(tmp_path, monkeypatch):
    monkeypatch.setattr('sys.argv', ['trials', '--output', str(tmp_path/'unused')])
    monkeypatch.setattr(trials, 'load_deepseek_config', lambda *_: pytest.fail('Credentials accessed'))
    with pytest.raises(SystemExit) as error:
        trials.main()
    assert error.value.code == 2
