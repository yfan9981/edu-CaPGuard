"""One authorized Qwen3 Flash API official30 batch; reuse current paired runner."""
import argparse
from dataclasses import asdict
from functools import partial
import json
from pathlib import Path

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import ModelSettings
from cap_agents.qwen_provider import MODEL, complete_qwen, load_qwen_config
from cap_agents.workflow_policy_worker import IMAGE
from experiments.robot_views import build_views
from experiments.runtime import ROOT, preflight_docker
from experiments.run_robot_all_tasks import check_batch_destination, load_task_pack, run_batch

VERSION = 'qwen3-flash-api-paired-single30-v2'


def check_destination(root: Path) -> None:
    """Preserve prior connectivity probes, but never overwrite an experiment."""
    check_batch_destination(root, preserve_connectivity_records=True)


def run_api_batch(root: Path, config: dict) -> dict:
    """One round, 30 shared initial policies, at most one fully checked C repair."""
    check_destination(root)
    load_task_pack()
    if config['model'] != MODEL:
        raise ValueError('This approved batch uses Qwen3-series qwen-flash')
    settings = ModelSettings(model=MODEL, temperature=.7, max_tokens=2048, timeout_seconds=60)
    provider = partial(complete_qwen, api_key=config['api_key'], base_url=config['base_url'])
    binding = dict(version=VERSION, provider='Alibaba Cloud Model Studio / Beijing',
        endpoint=config['base_url'].rstrip('/')+'/chat/completions',
        model=MODEL, model_family='Qwen3 Flash', model_settings=asdict(settings),
        model_documentation='https://help.aliyun.com/zh/model-studio/qwen-flash',
        documented_equivalent_snapshot='qwen-flash-2025-07-28',
        version_limitation='Requested/reported alias retained; no provider weight digest is exposed.',
        selection='Available Qwen3 lightweight candidate; weaker performance is a hypothesis, not a measured fact.',
        provider_seed=None, enable_thinking=False, enable_search=False, top_p=1.0,
        retries=0, initial_calls=30, maximum_repair_calls=30,
        prior_probe_scope='api_connectivity is separate and is not counted as benchmark generation')
    saved = False

    def recorded_provider(messages, actual_settings):
        nonlocal saved
        if actual_settings != settings:
            raise RuntimeError('Frozen Qwen settings changed')
        if not saved:
            write_json(root/'provider.json', binding)
            saved = True
        return provider(messages, actual_settings)

    result = run_batch(root, recorded_provider, settings, use_standing_human_feedback=False,
                      continue_after_length=True, repetition_id=VERSION+'-01',
                      preserve_connectivity_records=True)
    build_views(root, render_playbacks=False)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--env-file', type=Path, default=ROOT/'.env')
    parser.add_argument('--allow-paid', action='store_true')
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('--allow-paid is required for 30 initial plus at most 30 repair calls')
    check_destination(args.output)
    load_task_pack()
    config = load_qwen_config(args.env_file)
    if config['model'] != MODEL:
        parser.error('This approved batch uses qwen-flash; no automatic model fallback')
    preflight_docker(image=IMAGE)
    batch = run_api_batch(args.output, config)
    print(json.dumps(dict(status=batch['status'], tasks=len(batch['tasks']), calls=len(batch['calls']))))
    if batch['status'] != 'completed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
