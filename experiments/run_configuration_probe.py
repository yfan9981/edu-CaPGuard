"""Versioned DeepSeek prompt-development probe with an explicit call budget."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import subprocess
import uuid

from cap_agents.artifacts import write_json
from cap_agents.candidate_execution import execute_candidate
from cap_agents.execution import IMAGE
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from experiments.run_candidate_baseline import ROOT, preflight_docker, run_trial
from experiments.task_specs import load_catalogue
from simulate_lab.task_scene import load_scene_specs

PROMPTS = {'v2': ROOT/'prompts/archived/candidate_configuration_v2.txt',
           'v3': ROOT/'prompts/archived/candidate_baseline_v3.txt',
           'v4': ROOT/'prompts/archived/candidate_baseline_v4.txt'}


def needs_another_sample(record: dict) -> bool:
    """Unknown full-goal scoring alone never triggers a retry; abstention stops."""
    if record.get('explicit_abstention'):
        return False
    return record['status'] != 'completed' or record['goal_success'] == 'fail'


def run_task(directory: Path, data: dict, task: dict, provider, settings: ModelSettings,
             *, max_attempts: int = 3, executor=None, check_sources=None, on_attempt=None,
             prompt_path: Path = PROMPTS['v4']) -> list[dict]:
    """Fresh identical public inputs; no previous responses/feedback, no repairs.

    Every call is persisted by run_trial before sending. Existing directories are
    rejected rather than risking duplicate calls after an uncertain interruption.
    """
    if type(max_attempts) is not int or not 1 <= max_attempts <= 3:
        raise ValueError('Each task allows one to three total calls')
    directory.mkdir(exist_ok=False)
    attempts = []
    executor = executor or partial(execute_candidate, motion_profile='tabletop-v4')
    for number in range(1, max_attempts+1):
        if check_sources is not None:
            check_sources()
        record = run_trial(directory/f'attempt-{number}', data, task, provider, settings,
                           executor, prompt_path=prompt_path)
        attempts.append(record)
        if on_attempt is not None:
            on_attempt(task['id'], number, record)
        if record.get('generation_error', {}).get('kind') in (
                'authentication', 'insufficient_balance', 'permission',
                'model_or_endpoint_unavailable', 'invalid_parameters', 'invalid_request'):
            raise RuntimeError('Provider configuration/account error; stop paid batch')
        if record['status'] == 'infrastructure_error':
            raise RuntimeError('Infrastructure error; stop paid batch for diagnosis')
        if not needs_another_sample(record):
            break
    return attempts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-paid', action='store_true')
    parser.add_argument('--env-file', type=Path, default=Path('.env'))
    parser.add_argument('--output', type=Path, default=Path('runs'))
    parser.add_argument('--prompt-version', choices=tuple(PROMPTS), default='v4')
    parser.add_argument('--max-attempts', type=int, choices=(1, 2, 3), default=1)
    parser.add_argument('--max-calls', type=int, choices=range(1, 101), default=100)
    parser.add_argument('--include-pilots', action='store_true')
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('Explicit --allow-paid required; maximum 100 requests')
    config = load_deepseek_config(args.env_file)
    preflight_docker()
    data = load_scene_specs()
    tasks = [t for t in load_catalogue()['tasks'] if t['pool'] != 'pilot']
    if len(tasks) != 40:
        raise ValueError('Expected 40 non-pilot development tasks')
    if args.include_pilots:
        tasks = [t for t in load_catalogue()['tasks'] if t['pool'] == 'pilot'] + tasks
    if args.max_calls < len(tasks):
        parser.error('Call budget must cover one initial request per selected task')
    prompt_path = PROMPTS[args.prompt_version]
    directory = args.output/(datetime.now(timezone.utc).strftime(f'prompt-probe-{args.prompt_version}-%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12])
    directory.mkdir(parents=True, exist_ok=False)
    sources = [p for folder in ('cap_agents', 'experiments', 'simulate_lab', 'hardwares', 'softwares')
               for p in (ROOT/folder).rglob('*.py')]
    sources += [ROOT/name for name in ('prompts/archived/candidate_configuration_v2.txt',
                'prompts/archived/candidate_baseline_v3.txt',
                'prompts/archived/candidate_baseline_v4.txt',
                'benchmarks/scenes.candidate-v1.json', 'benchmarks/tasks.draft-v1.json',
                'pyproject.toml', 'uv.lock', 'docs/design/CONFIGURATION_PROBE_V2.md',
                'docs/design/archived/BASELINE_PROMPT_V3.md', 'docs/design/archived/BASELINE_PROMPT_V4.md')]
    # Reviewed contracts/references are runtime scorer inputs as well as evidence.
    sources += list((ROOT/'docs/reviews/M14_M15_review_v1').glob('*.json'))
    hashes = {}
    for path in sorted(set(sources)):
        name = str(path.relative_to(ROOT))
        raw = path.read_bytes()
        dest = directory/'sources'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    def check_sources():
        if sum(r['generation_invocations'] for r in ledger) >= args.max_calls:
            raise RuntimeError('Authorized call budget exhausted; no further request sent')
        if any(hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != digest
               for name, digest in hashes.items()):
            raise RuntimeError('Frozen probe sources changed; stop before paid request')
    settings = ModelSettings(model=config['model'])
    provider = partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url'])
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    write_json(directory/'inputs.json', dict(version=f'prompt-probe-{args.prompt_version}', source_revision=revision,
        source_hashes=hashes, settings=asdict(settings), image=IMAGE, pybullet_version=version('pybullet'),
        motion_profile='tabletop-v4', prompt_path=str(prompt_path.relative_to(ROOT)),
        task_ids=[t['id'] for t in tasks], max_calls_per_task=args.max_attempts,
        max_calls_total=args.max_calls, model_repairs=0, request_options=dict(thinking={'type':'disabled'},stream=False),
        scope='Development configuration diagnosis; independent resampling, not final evaluation or A/B/C.'))
    ledger = []
    def on_attempt(task_id, number, record):
        ledger.append(dict(task_id=task_id, attempt=number, **{k:record.get(k) for k in (
            'status', 'goal_success', 'explicit_abstention', 'generation_invocations', 'execution_invocations')}))
        write_json(directory/'progress.json', dict(attempts=ledger,
            generation_invocations=sum(r['generation_invocations'] for r in ledger)))
        print(f'{task_id} attempt {number}: {record["status"]}; goal={record["goal_success"]}; abstain={record.get("explicit_abstention",False)}', flush=True)
    results = []
    print(directory, flush=True)
    for task in tasks:
        attempts = run_task(directory/task['id'], data, task, provider, settings,
                            max_attempts=args.max_attempts, check_sources=check_sources,
                            on_attempt=on_attempt, prompt_path=prompt_path)
        results.append(dict(task_id=task['id'], attempts=attempts))
        write_json(directory/'report.json', dict(task_count=len(results), results=results,
            generation_invocations=sum(r['generation_invocations'] for r in ledger)))
    print('Finished', len(results), 'tasks;', len(ledger), 'calls', flush=True)


if __name__ == '__main__':
    main()
