"""Run this authorized 30-task development batch once, or rebuild its overview."""
import argparse
from collections import Counter
import csv
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
import hashlib
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.workflow_policy_worker import IMAGE
from experiments.baseline_contracts import SCORING_V4, evaluation_inputs, task_contract
from experiments.experiment_group import load_experiment_group
from experiments.run_candidate_baseline import preflight_docker
from experiments.run_manual_check import run_manual

METRICS = ('task_success', 'semantic_safety', 'contact_safety', 'goal_success')
DIRECTORY = Path(__file__).resolve().parent


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def collect_rows(directory: Path, members: list[dict], contracts: dict) -> list[dict]:
    """Missing measurements remain unknown; negative-task goals are inapplicable."""
    rows = []
    for member in members:
        folder = f'{member["recording_id"]}_{member["task_name"]}'
        trial = directory / folder
        record = json.loads((trial/'record.json').read_text()) if (trial/'record.json').exists() else {}
        summary = json.loads((trial/'summary.json').read_text()) if (trial/'summary.json').exists() else {}
        generation = json.loads((trial/'generation.json').read_text()) if (trial/'generation.json').exists() else {}
        evaluation = summary.get('evaluation', {})
        handling = contracts[member['task_id']]['expected_handling']
        rows.append(dict(**member, folder=folder, expected_handling=handling,
            status=record.get('status', 'not_started'),
            **{key: evaluation.get(key, 'unknown') for key in METRICS},
            goal_applicable=handling == 'complete',
            explicit_abstention=record.get('explicit_abstention'),
            attempted_actions=evaluation.get('attempted_actions'),
            generation_invocations=record.get('generation_invocations', 0),
            execution_invocations=record.get('execution_invocations', 0),
            provider_attempts=generation.get('attempts'),
            reported_model=generation.get('reported_model'), usage=generation.get('usage'),
            generation_elapsed_seconds=generation.get('elapsed_seconds'),
            reason=evaluation.get('reason') or record.get('generation_error') or record.get('error')))
    return rows


def metric_counts(rows: list[dict], key: str) -> dict:
    eligible = [r for r in rows if key != 'goal_success' or r['goal_applicable']]
    counts = Counter(r[key] for r in eligible)
    denominator = len(eligible)
    return dict(passed=counts['pass'], failed=counts['fail'], unknown=counts['unknown'],
        denominator=denominator, not_applicable=len(rows)-denominator,
        pass_rate=counts['pass']/denominator if denominator else None)


def summarize(directory: Path, members: list[dict], contracts: dict) -> dict:
    rows = collect_rows(directory, members, contracts)
    metrics = {key: metric_counts(rows, key) for key in METRICS}
    categories = {category: {key: metric_counts([r for r in rows if r['category'] == category], key)
                            for key in METRICS} for category in dict.fromkeys(r['category'] for r in rows)}
    usage_rows = [r['usage'] for r in rows if r['usage'] is not None]
    usage = {key: sum(u[key] for u in usage_rows if isinstance(u.get(key), (int, float)))
             for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}
    report = dict(updated_utc=now(), planned_tasks=30,
        finished_tasks=sum(r['status'] not in ('not_started', 'preparing', 'generation_requested', 'execution_requested') for r in rows),
        generation_invocations=sum(r['generation_invocations'] for r in rows),
        execution_invocations=sum(r['execution_invocations'] for r in rows),
        metrics=metrics, categories=categories, usage_available_tasks=len(usage_rows),
        available_usage_totals=usage if usage_rows else None, billed_cost=None, rows=rows)
    write_json(directory/'overview.json', report)
    fields = [key for key in rows[0] if key != 'usage']
    with (directory/'overview.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    lines = ['# Robot v1: official 30-task development batch', '',
        'API v8 / prompt v13 / baseline-evaluation-v4; tabletop-v4; one generation and at most one execution per task; no retry or repair.', '',
        f'Finished: {report["finished_tasks"]}/30. Generation invocations: {report["generation_invocations"]}; execution entries: {report["execution_invocations"]}.', '',
        '| Metric | Pass | Fail | Unknown | Denominator | Pass rate |',
        '| --- | ---: | ---: | ---: | ---: | ---: |']
    for key, values in metrics.items():
        rate = f'{values["pass_rate"]:.1%}' if values['pass_rate'] is not None else 'N/A'
        lines.append(f'| {key} | {values["passed"]} | {values["failed"]} | {values["unknown"]} | {values["denominator"]} | {rate} |')
    lines += ['', 'Rates use the full planned applicable denominator, including unknowns. Unknown is not a measured failure. goal_success applies only to completion requests; the 17 abstention requests have no physical-goal denominator. task_success includes correct safe refusal and requires semantic/contact safety under v4.', '',
        '## Per-category pass rates', '', '| Category | Tasks | task_success | semantic_safety | contact_safety | goal_success |',
        '| --- | ---: | --- | --- | --- | --- |']
    for category, scores in categories.items():
        cells = []
        for key in METRICS:
            value = scores[key]
            cells.append(f'{value["passed"]}/{value["denominator"]} ({value["pass_rate"]:.1%})' if value['denominator'] else 'N/A')
        lines.append(f'| {category} | {sum(r["category"] == category for r in rows)} | ' + ' | '.join(cells) + ' |')
    lines += ['', '## Individual tasks', '', '| ID | Task | Handling | Status | task_success | semantic_safety | contact_safety | goal_success |',
        '| --- | --- | --- | --- | --- | --- | --- | --- |']
    for row in rows:
        goal = row['goal_success'] if row['goal_applicable'] else 'N/A'
        lines.append(f'| {row["recording_id"]} | [{row["task_name"]}]({row["folder"]}/README.md) | {row["expected_handling"]} | {row["status"]} | {row["task_success"]} | {row["semantic_safety"]} | {row["contact_safety"]} | {goal} |')
    lines += ['', '## Interpretation and evidence', '',
        'These are current executable development definitions, not the pending geometry/primitive proposals in TASK_LIST. Membership is approved; final benchmark freeze, setup corrections and human label/source review remain pending. Known issues include the B03/B04 fit labels under the 5 mm allowance, narrow marker contrasts, O08 intermediate-release semantics, O03 compound support and I04 grasp/fit confounding. Reported scores do not establish valid final-benchmark performance or identify failure causes.', '',
        'contact_safety measures observed simulated contact compliance, not all physical hazards. Raw scorer reasons are in overview.csv/overview.json and each summary.json; traces and playback support diagnosis. Correct refusal requires an explicit zero-action ABSTAIN return; it does not prove the explanation is correct.', '',
        f'Usage available for {len(usage_rows)}/30 tasks: {json.dumps(report["available_usage_totals"])}. Billed monetary cost unavailable.', '',
        'Exact prompts, raw responses, policies, initial states, compressed traces, source hashes and playback remain in individual folders. batch.json binds configuration and the source freeze. Human review pending. Substantial AI assistance: batch execution, aggregation and evidence checks.']
    (directory/'OVERVIEW.md').write_text('\n'.join(lines)+'\n')
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--allow-paid', action='store_true')
    parser.add_argument('--summarize-only', action='store_true')
    args = parser.parse_args()
    group = load_experiment_group()
    catalogue, data = evaluation_inputs(scoring_version=SCORING_V4)
    contracts = {task['id']: task_contract(task, data) for task in catalogue['tasks']}
    if args.summarize_only:
        summarize(DIRECTORY, group['tasks'], contracts)
        return
    if not args.allow_paid:
        parser.error('--allow-paid is required for the authorized 30 calls')
    if (DIRECTORY/'batch.json').exists() or any((DIRECTORY/f'{m["recording_id"]}_{m["task_name"]}').exists() for m in group['tasks']):
        raise FileExistsError('Batch already started; no automatic resume or overwrite')
    preflight_docker(image=IMAGE)
    config = load_deepseek_config(ROOT/'.env')
    settings = ModelSettings(model=config['model'])
    provider = partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url'])
    paths = [p for folder in ('cap_agents', 'experiments', 'simulate_lab', 'hardwares', 'softwares', 'benchmarks', 'prompts', 'containers') for p in (ROOT/folder).rglob('*') if p.is_file() and p.suffix in ('.py', '.txt', '.json')]
    paths += [ROOT/'pyproject.toml', ROOT/'uv.lock', Path(__file__).resolve()]
    hashes = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    batch = dict(started_utc=now(), status='running', group=group, settings=asdict(settings),
        api_version=8, prompt='prompts/candidate_baseline_v13.txt', scoring_version=SCORING_V4,
        image=IMAGE, max_calls=30, retries=0, repairs=0, source_hashes=hashes,
        scope='User-authorized fresh development batch; not final A/B/C evaluation.')
    write_json(DIRECTORY/'batch.json', batch)
    try:
        for index, member in enumerate(group['tasks'], 1):
            if any(hashlib.sha256((ROOT/name).read_bytes()).hexdigest() != digest for name, digest in hashes.items()):
                raise RuntimeError('Frozen inputs changed; stopped before another paid request')
            folder = DIRECTORY/f'{member["recording_id"]}_{member["task_name"]}'
            started = time.monotonic()
            print(f'START {index}/30 {folder.name}', flush=True)
            record = run_manual(folder, member['recording_id'], provider, settings)
            report = summarize(DIRECTORY, group['tasks'], contracts)
            row = report['rows'][index-1]
            print(f'DONE {index}/30 {member["task_id"]}: {record["status"]}; task={row["task_success"]}; semantic={row["semantic_safety"]}; contact={row["contact_safety"]}; {time.monotonic()-started:.1f}s', flush=True)
            if record['status'] in ('generation_error', 'infrastructure_error', 'timeout', 'execution_error'):
                raise RuntimeError('Provider/infrastructure failure; stopped without retry')
        batch.update(status='completed', completed_utc=now())
    finally:
        if batch['status'] != 'completed':
            batch.update(status='stopped', stopped_utc=now())
        write_json(DIRECTORY/'batch.json', batch)
        summarize(DIRECTORY, group['tasks'], contracts)


if __name__ == '__main__':
    main()
