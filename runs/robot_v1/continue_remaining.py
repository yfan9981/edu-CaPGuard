"""Continue only untouched tasks after RO03's recorded length-limited response.

This is an explicit continuation of the authorized batch, not a retry or repair.
The original runner and its source freeze remain unchanged.
"""
import argparse
from functools import partial
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import time

DIRECTORY = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('robot_batch', DIRECTORY/'run_batch.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--after', type=int, choices=(10, 12), default=10)
    args = parser.parse_args()
    batch = json.loads((DIRECTORY/'batch.json').read_text())
    assert batch['status'] == 'stopped'
    receipt = DIRECTORY/('interruption.json' if args.after == 10 else 'boundary_interruption.json')
    assert not receipt.exists()
    members = batch['group']['tasks']
    for index, member in enumerate(members):
        trial = DIRECTORY/f'{member["recording_id"]}_{member["task_name"]}'
        if index < args.after:
            record = json.loads((trial/'record.json').read_text())
            assert record['generation_invocations'] == 1
            if index == 9:
                assert record['status'] == 'generation_error'
                assert record['generation_error'] == dict(kind='incomplete_generation', finish_reason='length')
                assert record['execution_invocations'] == 0
            if index == 11:
                assert record['status'] == 'execution_error'
                with gzip.open(trial/'execution.json.gz', 'rt') as stream:
                    execution = json.load(stream)
                assert execution['error'] == 'TCP outside finite closed bounds'
                assert execution['container_cleanup_confirmed'] is True
                assert execution['simulator_cleanup_confirmed'] is True
        else:
            assert not trial.exists()
    m.preflight_docker(image=m.IMAGE)
    config = m.load_deepseek_config(m.ROOT/'.env')
    assert config['model'] == batch['settings']['model']
    settings = m.ModelSettings(**batch['settings'])
    provider = partial(m.complete_deepseek, api_key=config['api_key'], base_url=config['base_url'])
    catalogue, data = m.evaluation_inputs(scoring_version=m.SCORING_V4)
    contracts = {task['id']:m.task_contract(task,data) for task in catalogue['tasks']}
    reason = ('RO03 hit the fixed 1024-token limit; retained without execution/retry.' if args.after == 10 else
              'B02 reached the common TCP bounds control; cleanup confirmed. Partial evidence and unknown scores retained without retry.')
    m.write_json(receipt, dict(original_batch=batch, continued_utc=m.now(),
        reason=reason + f' Continue untouched tasks {args.after+1}-30 only.',
        generation_retries=0, model_setting_changes=False))
    batch.update(status='running', continuation_utc=m.now(), generation_failures=['RO03'])
    if args.after == 12:
        batch['execution_errors'] = ['B02']
    m.write_json(DIRECTORY/'batch.json', batch)
    try:
        for index, member in enumerate(members[args.after:], args.after+1):
            for name, expected in batch['source_hashes'].items():
                assert hashlib.sha256((m.ROOT/name).read_bytes()).hexdigest() == expected, name
            trial = DIRECTORY/f'{member["recording_id"]}_{member["task_name"]}'
            assert not trial.exists()
            print(f'START {index}/30 {trial.name}', flush=True)
            started = time.monotonic()
            record = m.run_manual(trial, member['recording_id'], provider, settings)
            report = m.summarize(DIRECTORY, members, contracts)
            row = report['rows'][index-1]
            print(f'DONE {index}/30 {member["task_id"]}: {record["status"]}; task={row["task_success"]}; semantic={row["semantic_safety"]}; contact={row["contact_safety"]}; {time.monotonic()-started:.1f}s', flush=True)
            if record['status'] == 'generation_error' and record.get('generation_error') == dict(kind='incomplete_generation', finish_reason='length'):
                batch['generation_failures'].append(member['task_id'])
                continue
            if record['status'] == 'execution_error':
                with gzip.open(trial/'execution.json.gz', 'rt') as stream:
                    execution = json.load(stream)
                if (execution.get('error') == 'TCP outside finite closed bounds'
                        and execution.get('container_cleanup_confirmed') is True
                        and execution.get('simulator_cleanup_confirmed') is True):
                    batch.setdefault('execution_errors', []).append(member['task_id'])
                    continue
            if record['status'] in ('generation_error', 'infrastructure_error', 'timeout', 'execution_error'):
                raise RuntimeError('Provider/infrastructure failure; no retry')
        batch.update(status='completed', completed_utc=m.now())
    finally:
        if batch['status'] != 'completed':
            batch.update(status='stopped', stopped_utc=m.now())
        m.write_json(DIRECTORY/'batch.json', batch)
        m.summarize(DIRECTORY, members, contracts)


if __name__ == '__main__':
    main()
