"""Replay saved policies once under adopted development contracts; zero LLM calls.

Writes one compressed execution per task and one compact report. Original raw
responses/prompts/policies are referenced in place, never regenerated or edited.
This validates evaluation plumbing, not fresh model performance on revised tasks.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import uuid
import zipfile

from cap_agents.artifacts import write_json
from cap_agents.candidate_execution import execute_candidate
from experiments.baseline_contracts import VERSION, evaluation_inputs, task_contract
from experiments.baseline_scoring import score_episode
from experiments.run_candidate_baseline import ROOT, preflight_docker, prepare_task
from simulate_lab.task_scene import canonical_hash


def evaluate_saved(batch: Path, output: Path, task_ids: list[str] | None = None) -> dict:
    """Run selected saved sources exactly once; never substitute for absent code."""
    preflight_docker()
    catalogue, data = evaluation_inputs()
    tasks = [t for t in catalogue['tasks'] if t['pool'] != 'pilot']
    if task_ids:
        if len(set(task_ids)) != len(task_ids) or not set(task_ids) <= {t['id'] for t in tasks}:
            raise ValueError('Unknown or duplicate development task')
        tasks = [t for t in tasks if t['id'] in task_ids]
    batch = batch.resolve()
    inputs = json.loads((batch/'inputs.json').read_text())
    for name in ('benchmarks/tasks.draft-v1.json', 'benchmarks/scenes.candidate-v1.json'):
        if inputs['source_hashes'][name] != hashlib.sha256((ROOT/name).read_bytes()).hexdigest():
            raise ValueError('Saved batch uses different historical task/scene sources')
    output.mkdir(parents=True, exist_ok=False)
    # Only changed/new runtime modules need a snapshot beyond the Git revision.
    names = ('cap_agents/candidate_execution.py', 'experiments/run_candidate_baseline.py',
             'experiments/baseline_contracts.py', 'experiments/baseline_scoring.py',
             'experiments/evaluate_baseline.py')
    with zipfile.ZipFile(output/'scoring-source.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name in names:
            archive.write(ROOT/name, name)
    metadata = dict(version=VERSION, llm_calls=0, saved_batch=str(batch),
                    saved_inputs_sha256=hashlib.sha256((batch/'inputs.json').read_bytes()).hexdigest(),
                    source_revision=subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                        capture_output=True, text=True, check=True).stdout.strip(),
                    source_hashes={name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in names},
                    evaluation_data_hash=canonical_hash(data),
                    interpretation='Historical policies on revised development contracts; not fresh LLM evaluation.',
                    task_ids=[t['id'] for t in tasks])
    runtime_paths = [p for folder in ('cap_agents', 'experiments', 'simulate_lab', 'hardwares', 'softwares')
                     for p in (ROOT/folder).rglob('*.py')]
    runtime_hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in runtime_paths}
    metadata['runtime_hashes'] = runtime_hashes
    write_json(output/'inputs.json', metadata)
    results = []
    for task in tasks:
        if any(hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != digest for name, digest in runtime_hashes.items()):
            raise RuntimeError('Frozen replay source changed; stop without retry')
        tid = task['id']
        directory = batch/tid/'attempt-1'
        original = json.loads((directory/'record.json').read_text())
        contract = task_contract(task, data)
        path = directory/'policy.py'
        if path.exists():
            initial, _, _ = prepare_task(data, task, evaluation_version=VERSION)
            execution = execute_candidate(path.read_text(), data, tid, initial,
                                          motion_profile='tabletop-v4', evaluation_version=VERSION)
            with gzip.open(output/f'{tid}.json.gz', 'wt', encoding='utf-8') as stream:
                json.dump(dict(contract=contract, execution=execution), stream, allow_nan=False, separators=(',', ':'))
        elif original['status'] == 'response_rejected':
            execution = dict(status='response_rejected')
        else:
            raise ValueError(f'{tid}: saved source missing without a response rejection')
        row = score_episode(contract, data, execution)
        row.update(policy_path=str(path) if path.exists() else None,
                   policy_sha256=hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None,
                   original_record_sha256=hashlib.sha256((directory/'record.json').read_bytes()).hexdigest(),
                   original_status=original['status'])
        results.append(row)
        report = dict(version=VERSION, llm_calls=0, task_count=len(results), results=results)
        write_json(output/'report.json', report)
        print(f'{tid}: {row["execution_status"]}; task={row["task_success"]}; '
              f'goal={row["goal_success"]}; contact={row["contact_safety"]}', flush=True)
        if execution['status'] in ('infrastructure_error', 'timeout'):
            raise RuntimeError(f'{tid}: stop after infrastructure/timeout; retained partial evidence')
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--saved-batch', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--task', action='append')
    args = parser.parse_args()
    output = args.output or Path('runs')/(datetime.now(timezone.utc).strftime('baseline-evaluation-%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12])
    print(output, flush=True)
    evaluate_saved(args.saved_batch, output, args.task)


if __name__ == '__main__':
    main()
