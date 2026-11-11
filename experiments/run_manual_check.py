"""One fresh development task: one paid request, contained execution and v4 score."""
import argparse
import ast
import builtins
from dataclasses import asdict
from functools import partial
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.workflow_policy_worker import IMAGE
from experiments.baseline_contracts import SCORING_V4, VERSION, evaluation_inputs
from experiments.experiment_group import DEFAULT_GROUP, find_group_task, load_experiment_group
from experiments.render_candidate_playback import render_playback
from experiments.rescore_contact import rescore
from experiments.run_candidate_baseline import ROOT, preflight_docker, run_trial


def rejection_details(directory: Path, status: str, execution: dict) -> dict:
    """Explain saved language failures without executing or revalidating policies."""
    if status != 'language_rejected':
        return {}
    details = {'error': execution.get('error'), 'source': 'execution.json.gz',
               'diagnostics': []}
    source_path = directory/'policy.py'
    if not source_path.exists():
        return details
    source = source_path.read_text()
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return details
    from cap_agents.workflow_policy_worker import ATTRIBUTES, BUILTINS, MANIPULATION_API
    names = set(BUILTINS) | set(MANIPULATION_API)
    names.update(n.name for n in tree.body if isinstance(n, ast.FunctionDef))
    for node in tree.body:
        if isinstance(node, ast.Import):
            names.update(a.asname or a.name.split('.')[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.update(a.asname or a.name for a in node.names)
    for node in ast.walk(tree):
        message = None
        if (details['error'] == 'undefined or indirect call' and isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name) and node.func.id not in names):
            if hasattr(builtins, node.func.id):
                message = f'{node.func.id}() is not in the allowed built-in function list.'
            else:
                message = f'{node.func.id}() is not an allowed API, import or defined helper.'
        elif (details['error'] == 'unsupported attribute' and isinstance(node, ast.Attribute)
              and node.attr not in ATTRIBUTES):
            message = f'.{node.attr} is not in the allowed attribute/method list.'
        if message:
            details['diagnostics'].append(dict(file='policy.py', line=node.lineno,
                code=ast.get_source_segment(source, node), message=message))
    return {'rejection': details}


def run_manual(directory: Path, task_id: str, provider, settings: ModelSettings, *, api_version: int = 8) -> dict:
    """Run once without overwrite/retry. Provider can be fake for offline checks."""
    if type(api_version) is not int or api_version not in (4, 5, 6, 7, 8):
        raise ValueError('Manual checks support API v4 through v8')
    prompt_name = {4: 'candidate_baseline_v7.txt', 5: 'candidate_baseline_v8.txt',
                   6: 'candidate_baseline_v9.txt', 7: 'candidate_baseline_v11.txt', 8: 'candidate_baseline_v13.txt'}[api_version]
    prompt_path = (ROOT/'prompts' if api_version == 8 else ROOT/'prompts/archived')/prompt_name
    if directory.exists():
        raise FileExistsError(f'Output already exists: {directory}')
    group = load_experiment_group()
    member = find_group_task(group, task_id)
    if member is not None:
        task_id = member['task_id']
    catalogue, data = evaluation_inputs(scoring_version=SCORING_V4)
    task = next((t for t in catalogue['tasks'] if t['id'] == task_id and t['pool'] != 'pilot'), None)
    if task is None:
        raise ValueError(f'Unknown development task: {task_id}')
    paths = [p for folder in ('cap_agents', 'experiments', 'simulate_lab', 'hardwares', 'softwares')
             for p in (ROOT/folder).rglob('*.py')]
    paths += [prompt_path, ROOT/'benchmarks/tasks.draft-v1.json',
              ROOT/'benchmarks/scenes.candidate-v1.json', DEFAULT_GROUP, ROOT/'pyproject.toml', ROOT/'uv.lock']
    paths += list((ROOT/'docs/reviews/M14_M15_review_v1').glob('*.json'))
    sources = {str(p.relative_to(ROOT)): p.read_bytes() for p in paths}
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT,
                              capture_output=True, text=True, check=True).stdout.strip()
    directory.parent.mkdir(parents=True, exist_ok=True)
    calls = 0

    def generate(messages, model_settings):
        nonlocal calls
        if calls:
            raise RuntimeError('Single-call limit exhausted')
        calls += 1
        # Bind actual inputs/source before the only transport attempt.
        write_json(directory/'inputs.json', dict(task_id=task_id, api_version=api_version,
            evaluation_version=VERSION, scoring_version=SCORING_V4, image=IMAGE,
            settings=asdict(settings), source_revision=revision,
            source_hashes={n: hashlib.sha256(raw).hexdigest() for n, raw in sources.items()},
            evaluation_data=data, max_calls=1, retries=0, repairs=0, motion_profile='tabletop-v4',
            experiment_scope=('approved_group_member_development_check' if member else
                              'development_reserve_diagnostic'),
            experiment_group=(dict(version=group['version'], task_id=member['task_id'],
                recording_id=member['recording_id'], task_name=member['task_name']) if member else None)))
        with zipfile.ZipFile(directory/'source.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, raw in sources.items():
                original = subprocess.run(['git', 'show', f'{revision}:{name}'], cwd=ROOT, capture_output=True)
                if original.returncode or original.stdout != raw:
                    archive.writestr(name, raw)
        return provider(messages, model_settings)

    record = run_trial(directory, data, task, generate, settings,
        prompt_path=prompt_path, evaluation_version=VERSION, api_version=api_version)
    playback = None
    execution_path = directory/'execution.json.gz'
    execution = {}
    if execution_path.exists():
        with gzip.open(execution_path, 'rt') as stream:
            execution = json.load(stream)
    try:
        if execution_path.exists() or record['status'] in ('response_rejected', 'language_rejected'):
            result_path = rescore(directory, scoring_version=SCORING_V4)
            result = json.loads(result_path.read_text())['evaluation']
            write_json(directory/'summary.json', dict(status=record['status'], evaluation=result,
                       primary_scoring_version=SCORING_V4,
                       **rejection_details(directory, record['status'], execution)))
        if execution_path.exists():
            with gzip.open(execution_path, 'rt') as stream:
                has_frames = bool(json.load(stream).get('physical_trace'))
            if has_frames:
                playback = render_playback(directory)
        (directory/'README.md').write_text(
            f'# {directory.name}\n\nTask: {task_id}; status: {record["status"]}.\n\n'
            'Primary score: summary.json / scoring-v4/result.json. Original v1 score: record.json.\n'
            'Exact prompts: messages.json; raw response: generation.json; source: policy.py.\n'
            + ('Recorded-pose playback: [playback.html](playback.html).\n' if playback else
               'No physical playback: no recorded physics frames. Inspect generation/record for the reason.\n')
            + '\nOne generation, at most one execution, no retry/repair. Human review pending.\n')
    finally:
        write_json(directory/'manifest.json', {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                   for p in sorted(directory.iterdir()) if p.is_file() and p.name != 'manifest.json'})
    return record


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', required=True, help='Recording ID (001-O01) or original task ID (O01); reserve IDs are development diagnostics')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--env-file', type=Path, default=ROOT/'.env')
    parser.add_argument('--api-version', type=int, choices=(4, 5, 6, 7, 8), default=8)
    parser.add_argument('--allow-paid', action='store_true')
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('--allow-paid is required for one new DeepSeek request')
    if args.output.exists():
        parser.error('Output already exists; choose a new directory')
    catalogue, _ = evaluation_inputs()
    member = find_group_task(load_experiment_group(), args.task)
    task_id = member['task_id'] if member else args.task
    if not any(t['id'] == task_id and t['pool'] != 'pilot' for t in catalogue['tasks']):
        parser.error('Unknown development task')
    preflight_docker(image=IMAGE)
    config = load_deepseek_config(args.env_file)
    record = run_manual(args.output, args.task,
        partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url']),
        ModelSettings(model=config['model']), api_version=args.api_version)
    print(f'{args.output}: {record["status"]}; see summary.json and playback.html if available')
    if record['status'] in ('generation_error', 'infrastructure_error', 'timeout', 'execution_error'):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
