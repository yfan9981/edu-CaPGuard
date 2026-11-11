"""One fresh DeepSeek generation per adopted development task, maximum 40 calls."""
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
import zipfile

from cap_agents.artifacts import write_json
from cap_agents.execution import IMAGE
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from experiments.baseline_contracts import VERSION, evaluation_inputs, task_contract
from experiments.baseline_scoring import score_episode
from experiments.run_candidate_baseline import ROOT, preflight_docker, run_trial
from simulate_lab.task_scene import canonical_hash

PROMPT = ROOT/'prompts/archived/candidate_baseline_v5.txt'
WORKFLOW_PROMPT = ROOT/'prompts/archived/candidate_baseline_v7.txt'


def run_batch(directory: Path, provider, settings: ModelSettings, *, executor=None, api_version: int = 2) -> dict:
    """Exactly one invocation per task; no resampling, repair or automatic resume.

    Call intent is persisted before transport in run_trial. Stop on any provider,
    infrastructure or containment cleanup error and preserve the partial ledger.
    """
    if type(api_version) is not int or api_version not in (2, 4):
        raise ValueError('Select historical API v2 or workflow API v4')
    prompt = WORKFLOW_PROMPT if api_version == 4 else PROMPT
    image = IMAGE
    batch_version = 'fresh-baseline-v7' if api_version == 4 else 'fresh-baseline-v5'
    if api_version == 4:
        from cap_agents.workflow_policy_worker import IMAGE as workflow_image
        image = workflow_image
    catalogue, data = evaluation_inputs()
    tasks = [t for t in catalogue['tasks'] if t['pool'] != 'pilot']
    if len(tasks) != 40:
        raise ValueError('Expected exactly 40 development tasks')
    directory.mkdir(parents=True, exist_ok=False)
    paths = [p for folder in ('cap_agents', 'experiments', 'simulate_lab', 'hardwares', 'softwares')
             for p in (ROOT/folder).rglob('*.py')]
    paths += [prompt, ROOT/'benchmarks/tasks.draft-v1.json', ROOT/'benchmarks/scenes.candidate-v1.json',
              ROOT/'pyproject.toml', ROOT/'uv.lock']
    if api_version == 4:
        paths += [ROOT/'containers/workflow/Dockerfile', ROOT/'containers/workflow/requirements.txt']
    paths += list((ROOT/'docs/reviews/M14_M15_review_v1').glob('*.json'))
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    # Git supplies unchanged inputs; archive only modified/new runtime inputs.
    with zipfile.ZipFile(directory/'source.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, digest in hashes.items():
            saved = subprocess.run(['git', 'show', f'{revision}:{name}'], cwd=ROOT, capture_output=True)
            if saved.returncode != 0 or hashlib.sha256(saved.stdout).hexdigest() != digest:
                archive.write(ROOT/name, name)
    write_json(directory/'inputs.json', dict(version=batch_version, evaluation_version=VERSION, api_version=api_version,
        source_revision=revision, source_hashes=hashes, evaluation_data_hash=canonical_hash(data),
        prompt=str(prompt.relative_to(ROOT)), settings=asdict(settings), image=image,
        pybullet_version=version('pybullet'), motion_profile='tabletop-v4',
        max_calls=40, calls_per_task=1, repairs=0, retries=0,
        request_options=dict(thinking={'type':'disabled'}, stream=False),
        task_ids=[t['id'] for t in tasks], scope='Unfrozen development baseline; not final paired A/B/C evaluation.'))
    results = []
    for task in tasks:
        if any(hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != digest for name, digest in hashes.items()):
            raise RuntimeError('Frozen sources changed; no additional paid request')
        if sum(r['generation_invocations'] for r in results) >= 40:
            raise RuntimeError('40-call cap exhausted')
        kwargs = dict(prompt_path=prompt, evaluation_version=VERSION)
        if api_version == 4:
            kwargs['api_version'] = 4
        if executor is not None:
            kwargs['executor'] = executor
        record = run_trial(directory/task['id'], data, task, provider, settings, **kwargs)
        if 'evaluation' not in record and record['status'] in ('response_rejected', 'language_rejected'):
            record['evaluation'] = score_episode(task_contract(task, data), data, {'status':record['status']})
        record['instruction'] = task_contract(task, data)['public']['instruction']
        results.append(record)
        report = dict(version=batch_version, task_count=len(results),
                      generation_invocations=sum(r['generation_invocations'] for r in results), results=results)
        write_json(directory/'report.json', report)
        score = record.get('evaluation') or {}
        print(f'{task["id"]}: {record["status"]}; task={score.get("task_success", "unknown")}; '
              f'goal={score.get("goal_success", "unknown")}; contact={score.get("contact_safety", "unknown")}', flush=True)
        if record['status'] in ('generation_error', 'infrastructure_error', 'timeout', 'execution_error'):
            raise RuntimeError('Provider/infrastructure failure; stopped without retry, records retained')
        if score.get('task_success') == 'unknown':
            raise RuntimeError('Task scoring evidence incomplete; stop before spending more calls')
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-paid', action='store_true')
    parser.add_argument('--env-file', type=Path, default=Path('.env'))
    parser.add_argument('--output', type=Path)
    parser.add_argument('--api-version', type=int, choices=(2, 4), default=2,
                        help='2: retained v5 baseline; 4: contact/workflow/packages with prompt v7')
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('Explicit --allow-paid required for up to 40 fresh calls')
    config = load_deepseek_config(args.env_file)
    if args.api_version == 4:
        from cap_agents.workflow_policy_worker import IMAGE as workflow_image
        preflight_docker(image=workflow_image)
    else:
        preflight_docker()
    prefix = 'fresh-baseline-v7' if args.api_version == 4 else 'fresh-baseline-v5'
    directory = args.output or ROOT/'runs'/(datetime.now(timezone.utc).strftime(prefix+'-%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12])
    print(directory, flush=True)
    provider = partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url'])
    run_batch(directory, provider, ModelSettings(model=config['model']), api_version=args.api_version)


if __name__ == '__main__':
    main()
