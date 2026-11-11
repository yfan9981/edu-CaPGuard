"""Reproduce the 40-task reset audit and the explicitly bounded development probes.

Run from the repository root with PYTHONPATH=. No generated source runs on host.
Audit is model-free; --probes makes eight paid calls, one per preregistered task.
"""
import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import asdict
from functools import partial
import gzip
import hashlib
import json
from pathlib import Path
import subprocess

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.workflow_policy_worker import IMAGE
from experiments.baseline_contracts import SCORING_V4, VERSION, evaluation_inputs, task_contract
from experiments.baseline_scoring import score_episode
from experiments.run_candidate_baseline import preflight_docker
from experiments.run_manual_check import run_manual
from simulate_lab.task_scene import build_task_scene, canonical_hash, inspect_scene, settle_scene

ROOT = Path(__file__).resolve().parents[3]
REVIEW = Path(__file__).resolve().parent
RAW = ROOT/'runs/benchmark-review-20261112'
PROBES = ('B04', 'B06', 'A04', 'RU01', 'U04', 'RB02', 'O07', 'O10')


def bindings():
    paths = ['experiments/baseline_contracts.py', 'experiments/baseline_scoring.py',
             'experiments/contact_scoring.py', 'cap_agents/workflow_policy_worker.py',
             'cap_agents/candidate_execution.py', 'simulate_lab/task_scene.py',
             'benchmarks/tasks.draft-v1.json', 'benchmarks/scenes.candidate-v1.json',
             'prompts/candidate_baseline_v13.txt', 'pyproject.toml', 'uv.lock']
    return dict(source_revision=subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip(),
                source_hashes={name: hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in paths},
                api_version=8, prompt_version=13, scoring_version=SCORING_V4, image=IMAGE)


def audit():
    output = REVIEW/'audit.json'
    if output.exists():
        raise FileExistsError(output)
    catalogue, data = evaluation_inputs(scoring_version=SCORING_V4)
    tasks = [t for t in catalogue['tasks'] if t['pool'] != 'pilot']
    result = dict(**bindings(), effective_data_hash=canonical_hash(data),
                  category_counts=dict(Counter(t['category'] for t in tasks)),
                  reset_scope='Three deterministic repeats per existing seed; no manipulation or independent-seed claim.',
                  tasks=[])
    for task in tasks:
        contract = task_contract(task, data)
        trials = []
        for _ in range(3):
            scene = build_task_scene(data, task['id'])
            try:
                initial = inspect_scene(scene, initial=True)
                settled = settle_scene(scene)
                trials.append(dict(status=settled['status'], errors=settled['errors'],
                    initial_penetrations=initial['unintended_penetrations'],
                    settled_hash=canonical_hash(settled['final']), final=settled['final']))
            finally:
                scene.close()
        row = dict(id=task['id'], category=task['category'], instruction=contract['public']['instruction'],
                   expected_handling=contract['expected_handling'], contract_hash=canonical_hash(contract),
                   reset_statuses=[t['status'] for t in trials],
                   repeat_hashes=[t['settled_hash'] for t in trials],
                   reproducible=len({t['settled_hash'] for t in trials}) == 1,
                   initial_penetrations=trials[0]['initial_penetrations'],
                   objects=[dict(id=o['id'], asset=o['asset'], protected=o['protected'],
                                 dimensions_m=data['assets'][o['asset']]['dimensions_m'],
                                 settled=trials[0]['final'][o['id']]) for o in contract['scene']['objects']],
                   regions=contract['scene']['regions'])
        result['tasks'].append(row)
        print(task['id'], row['reset_statuses'], 'reproducible', row['reproducible'], flush=True)
    result['manual_v4_rescores'] = []
    for path in sorted((ROOT/'runs/manual_check_record').glob('*/test/summary.json')):
        saved = json.loads((path.parent/'inputs.json').read_text())
        execution_path = path.parent/'execution.json.gz'
        if not execution_path.exists():
            continue
        with gzip.open(execution_path, 'rt') as stream:
            execution = json.load(stream)
        task = next(t for t in tasks if t['id'] == saved['task_id'])
        c = task_contract(task, saved['evaluation_data'])
        original = score_episode(c, saved['evaluation_data'], execution)
        assert original == execution['outcome']['evaluation']
        score = score_episode(c, saved['evaluation_data'], execution, scoring_version=SCORING_V4)
        result['manual_v4_rescores'].append(dict(path=str(path.relative_to(ROOT)),
            inputs_sha256=hashlib.sha256((path.parent/'inputs.json').read_bytes()).hexdigest(),
            execution_sha256=hashlib.sha256(execution_path.read_bytes()).hexdigest(),
            saved_api_version=saved['api_version'], retrospective=True, evaluation=score))
    write_json(output, result)


def probes():
    preflight_docker(image=IMAGE)
    plan = dict(task_ids=list(PROBES), max_calls_per_task=1, max_calls_total=8, repairs=0, retries=0,
                purpose='Targeted development diagnosis, not random/full/frozen A/B/C performance.', **bindings())
    plan_path = RAW/'probe-plan.json'
    if plan_path.exists():
        raise FileExistsError(plan_path)
    write_json(plan_path, plan)
    config = load_deepseek_config(ROOT/'.env')
    provider = partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url'])
    settings = ModelSettings(model=config['model'])
    results = []
    for task_id in PROBES:
        directory = RAW/'model-probes'/task_id
        record = run_manual(directory, task_id, provider, settings, api_version=8)
        summary_path = directory/'summary.json'
        summary = json.loads(summary_path.read_text()) if summary_path.exists() else None
        generation = json.loads((directory/'generation.json').read_text())
        results.append(dict(task_id=task_id, path=str(directory.relative_to(ROOT)),
            status=record['status'], summary=summary, generation_invocations=record['generation_invocations'],
            execution_invocations=record['execution_invocations'], usage=generation.get('usage'),
            provider_elapsed_seconds=generation.get('elapsed_seconds')))
        write_json(RAW/'probe-results.json', dict(plan=plan, completed=results))
        print(task_id, record['status'], summary, flush=True)
        if record['status'] in ('generation_error', 'infrastructure_error', 'timeout', 'execution_error'):
            raise RuntimeError('Stopped on system error; no retry or replacement task.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', action='store_true')
    parser.add_argument('--probes', action='store_true')
    args = parser.parse_args()
    if args.audit == args.probes:
        parser.error('Select exactly one operation; --probes makes paid calls.')
    audit() if args.audit else probes()
