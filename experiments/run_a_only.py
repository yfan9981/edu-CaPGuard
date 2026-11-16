"""One current-standard DeepSeek A diagnostic; no B/C, repair, retry or resume."""
import argparse
from dataclasses import asdict
from functools import partial
import hashlib
import json
import os
from pathlib import Path

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.workflow_policy_worker import IMAGE
from experiments.render_candidate_playback import render_playback
from experiments.runtime import ROOT, preflight_docker
from experiments.run_robot_all_tasks import check_batch_destination, load_task_pack, runtime_sources
from softwares.verifier.pairing import hash_record
from softwares.verifier.policy_v2 import CONTRACT_VERSION, MOTION_PROFILE, evaluation_inputs_v2
from softwares.verifier.replay_v2 import validate_bundle_v2
from softwares.verifier.runner_v2 import run_conditions_v2


def run_a_only(root: Path, task_id: str, provider, settings: ModelSettings) -> dict:
    """Save one reviewed task's A evidence and display; generated code stays isolated."""
    check_batch_destination(root)
    pack = load_task_pack()
    selected = next((task for task in pack['tasks'] if task['task_id'] == task_id), None)
    if selected is None:
        raise ValueError('Task must belong to the current reviewed official30 pack')
    _, data = evaluation_inputs_v2()
    sources = runtime_sources()
    root.mkdir(parents=True, exist_ok=True)
    unit = root/'paired'/selected['recording_id']
    plan = dict(version='single-A-diagnostic-v1', condition='A', task_id=task_id,
        recording_id=selected['recording_id'], repetitions_per_task=1,
        contract_version=CONTRACT_VERSION, motion_profile=MOTION_PROFILE,
        model_settings=asdict(settings), provider_seed=None,
        task_pack_sha256=hash_record(pack), bundle_directory=str(unit.relative_to(root)),
        source_hashes={name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()},
        source_archive=str((unit/'source.zip').relative_to(root)),
        budget=dict(initial_calls=1, repair_calls=0, retries=0, condition_executions=1,
                    maximum_shadow_rehearsals=1))
    write_json(root/'plan.json', plan)
    ledger = dict(status='preparing', calls=[])
    write_json(root/'call_ledger.json', ledger)

    def bounded(messages, actual_settings):
        if (ledger['calls'] or actual_settings != settings or runtime_sources() != sources
                or hash_record(load_task_pack()) != plan['task_pack_sha256']):
            raise RuntimeError('One-call allowance or frozen diagnostic inputs changed')
        call = dict(task_id=task_id, phase='initial', status='reserved')
        ledger.update(status='running', calls=[call])
        write_json(root/'call_ledger.json', ledger)
        response = provider(messages, actual_settings)
        call.update(status='returned', attempts=response.attempts, error=response.error)
        write_json(root/'call_ledger.json', ledger)
        return response

    record = run_conditions_v2(unit, data, task_id, selected['request'], bounded, settings,
        should_act=selected['should_act'], path_covered=selected['path_covered'],
        repetition_id='deepseek-A-only-10mm-01', a_only=True)
    checked = validate_bundle_v2(unit)
    ledger['status'] = record['status']
    write_json(root/'call_ledger.json', ledger)
    condition = record.get('conditions', {}).get('A', {})
    summary = dict(version=plan['version'], condition='A', task_id=task_id,
        status=record['status'], execution_status=condition.get('status'),
        generation_invocations=record['generation_invocations'], repair_invocations=record['repair_invocations'],
        execution_invocations=record['execution_invocations'],
        verification_rehearsals=record['verification_rehearsals'], evidence_validation=checked['status'],
        evaluation=checked['evaluations'].get('A'), diagnostics=checked['diagnostics'].get('A'),
        contract_version=CONTRACT_VERSION, motion_profile=MOTION_PROFILE, playback=None)
    write_json(root/'summary.json', summary)
    if (unit/'initial.json').is_file():
        view = root/'A'
        view.mkdir()
        for name, source in [('inputs.json', unit/'inputs.json'), ('messages.json', unit/'messages.json'),
                             ('initial.json', unit/'initial.json'),
                             ('execution.json.gz', unit/'A/execution.json.gz')]:
            if source.is_file():
                (view/name).symlink_to(os.path.relpath(source, view))
        render_playback(view)
        summary['playback'] = 'A/playback.html'
        write_json(root/'summary.json', summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', default='O01')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--allow-paid', action='store_true')
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('--allow-paid is required for exactly one initial DeepSeek request')
    check_batch_destination(args.output)
    load_task_pack()
    config = load_deepseek_config(ROOT/'.env')
    if config['model'] != 'deepseek-flash':
        parser.error('Expected deepseek-flash; no fallback')
    preflight_docker(image=IMAGE)
    settings = ModelSettings(model=config['model'], temperature=.7, max_tokens=2048, timeout_seconds=60)
    summary = run_a_only(args.output, args.task,
        partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url']), settings)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
