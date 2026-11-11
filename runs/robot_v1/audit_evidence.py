"""Check saved batch bindings and reproduce scores; no generation or execution."""
import csv
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

DIRECTORY = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('robot_batch', DIRECTORY/'run_batch.py')
batch_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(batch_module)

from cap_agents.artifacts import write_json
from cap_agents.robot_v1 import extract_policy
from experiments.baseline_scoring import score_episode
from simulate_lab.task_scene import canonical_hash


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    batch = json.loads((DIRECTORY/'batch.json').read_text())
    assert batch['status'] == 'completed'
    for name, expected in batch['source_hashes'].items():
        assert digest(batch_module.ROOT/name) == expected, name
    group = batch['group']
    catalogue, _ = batch_module.evaluation_inputs(scoring_version=batch_module.SCORING_V4)
    tasks = {task['id']: task for task in catalogue['tasks']}
    checks = []
    hashes = set()
    source_revisions = set()
    for member in group['tasks']:
        directory = DIRECTORY/f'{member["recording_id"]}_{member["task_name"]}'
        manifest_paths = [directory/'manifest.json']
        if (directory/'scoring-v4/manifest.json').exists():
            manifest_paths.append(directory/'scoring-v4/manifest.json')
        for manifest_path in manifest_paths:
            for name, expected in json.loads(manifest_path.read_text()).items():
                assert digest(manifest_path.parent/name) == expected, str(manifest_path.parent/name)
        inputs = json.loads((directory/'inputs.json').read_text())
        record = json.loads((directory/'record.json').read_text())
        generation = json.loads((directory/'generation.json').read_text())
        messages = json.loads((directory/'messages.json').read_text())
        summary = json.loads((directory/'summary.json').read_text()) if (directory/'summary.json').exists() else None
        scoring = json.loads((directory/'scoring-v4/result.json').read_text()) if (directory/'scoring-v4/result.json').exists() else None
        assert inputs['api_version'] == 8
        assert inputs['settings'] == batch['settings']
        assert inputs['scoring_version'] == batch_module.SCORING_V4
        assert inputs['task_id'] == record['task_id'] == member['task_id']
        assert inputs['experiment_group'] == dict(version=group['version'], **{k:member[k] for k in ('task_id','recording_id','task_name')})
        assert inputs['max_calls'] == record['generation_invocations'] == generation['attempts'] == 1
        assert inputs['retries'] == inputs['repairs'] == 0
        if record['status'] == 'generation_error':
            assert generation['error'] == dict(kind='incomplete_generation', finish_reason='length')
            assert generation['finish_reason'] == 'length'
            assert generation['usage']['completion_tokens'] == batch['settings']['max_tokens']
        else:
            assert generation['error'] is None
            assert generation['finish_reason'] == 'stop'
        assert record['execution_invocations'] in (0, 1)
        for name, expected in inputs['source_hashes'].items():
            assert digest(batch_module.ROOT/name) == expected, name
        source_revisions.add(inputs['source_revision'])
        data = inputs['evaluation_data']
        hashes.add(canonical_hash(data))
        contract = batch_module.task_contract(tasks[member['task_id']], data)
        assert messages[1] == dict(role='user', content=contract['public']['instruction'])
        assert hashlib.sha256(messages[0]['content'].encode()).hexdigest() == batch['source_hashes'][batch['prompt']]
        if record['status'] == 'generation_error':
            assert record['execution_invocations'] == 0
            assert not (directory/'execution.json.gz').exists()
            assert summary is scoring is None
            checks.append(dict(task_id=member['task_id'], status=record['status'],
                manifests_valid=True, prompt_and_source_bound=True, one_generation=True,
                score_reproduced=None, initial_and_cleanup_verified=None,
                reason='Length-limited generation preserved; no execution or measurable task/safety score.'))
            continue
        assert summary['primary_scoring_version'] == batch_module.SCORING_V4
        if (directory/'policy.py').exists():
            assert (directory/'policy.py').read_text() == extract_policy(generation['text'])
        if (directory/'execution.json.gz').exists():
            with gzip.open(directory/'execution.json.gz', 'rt') as stream:
                execution = json.load(stream)
            assert scoring['execution_sha256'] == digest(directory/'execution.json.gz')
            if execution['status'] != 'language_rejected':
                assert execution['initial_state_matches'] is True
                assert execution['initial'] == json.loads((directory/'initial.json').read_text())
                assert execution['image'] == batch['image']
                assert execution['container_cleanup_confirmed'] is True
                assert execution['simulator_cleanup_confirmed'] is True
                assert (directory/'playback.html').exists() == bool(execution.get('physical_trace'))
        else:
            assert record['status'] == 'response_rejected'
            execution = dict(status=record['status'])
        reproduced = score_episode(contract, data, execution, scoring_version=batch_module.SCORING_V4)
        # JSON serializes in-memory tuple diagnostics as arrays.
        assert summary['evaluation'] == scoring['evaluation'], member['task_id']
        assert canonical_hash(summary['evaluation']) == canonical_hash(reproduced), member['task_id']
        assert scoring['inputs_sha256'] == digest(directory/'inputs.json')
        checks.append(dict(task_id=member['task_id'], status=record['status'],
            manifests_valid=True, prompt_and_source_bound=True, one_generation=True,
            score_reproduced=True, initial_and_cleanup_verified=execution['status'] not in ('language_rejected','response_rejected')))
    assert len(hashes) == len(source_revisions) == 1
    report = json.loads((DIRECTORY/'overview.json').read_text())
    assert report['finished_tasks'] == report['generation_invocations'] == 30
    with (DIRECTORY/'overview.csv').open(newline='') as stream:
        csv_rows = list(csv.DictReader(stream))
    assert len(csv_rows) == len(report['rows']) == 30
    for key in batch_module.METRICS:
        assert report['metrics'][key] == batch_module.metric_counts(report['rows'], key)
        assert [r[key] for r in csv_rows] == [r[key] for r in report['rows']]
    write_json(DIRECTORY/'audit.json', dict(status='passed', audited_utc=batch_module.now(),
        task_count=len(checks), sources_unchanged=True, common_evaluation_data_hash=next(iter(hashes)),
        source_revision=next(iter(source_revisions)), metrics_and_csv_verified=True,
        model_calls=0, policy_executions=0, checks=checks))
    manifest = {p.name:digest(p) for p in DIRECTORY.iterdir() if p.is_file() and p.name != 'manifest.json'}
    for member in group['tasks']:
        folder = f'{member["recording_id"]}_{member["task_name"]}'
        for name in ('manifest.json','scoring-v4/manifest.json'):
            if (DIRECTORY/folder/name).exists():
                manifest[f'{folder}/{name}'] = digest(DIRECTORY/folder/name)
    write_json(DIRECTORY/'manifest.json', manifest)
    print(f'Passed: {len(checks)} task manifests/bindings/scores; overview denominators and CSV; zero calls/executions.')


if __name__ == '__main__':
    main()
