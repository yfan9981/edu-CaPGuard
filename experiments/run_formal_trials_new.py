"""Authorized DeepSeek/Qwen three-round comparison under the frozen v8 stack."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
import hashlib
import gzip
import json
from pathlib import Path
import subprocess
import time

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import ModelSettings, ProviderResult, complete_deepseek, load_deepseek_config
from cap_agents.qwen_provider import complete_qwen, load_qwen_config
from cap_agents.workflow_policy_worker import IMAGE
from experiments.runtime import ROOT, preflight_docker
from experiments.run_paired_trials import run_trials
from experiments.run_robot_all_tasks import DEFAULT_TASK_PACK, load_task_pack, runtime_sources
from softwares.verifier.pairing import hash_record
from softwares.verifier.replay_v2 import validate_bundle_v2
from softwares.verifier.runner_v2 import REPAIR_PROTOCOL_VERSION, RUNNER_VERSION
from softwares.verifier.scoring_v3 import SCORING_VERSION

VERSION = 'deepseek-qwen-three-round-v3-comparison-v1'
MODELS = {'deepseek': 'deepseek-flash', 'qwen': 'qwen-flash'}


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def _sources() -> dict[str, str]:
    return {name: hashlib.sha256(raw).hexdigest() for name, raw in runtime_sources().items()}


def _destination(root: Path) -> None:
    if any(part.casefold() == 'archived' for part in (*root.parts, *root.resolve().parts)):
        raise PermissionError('New trials must not access archived directories')
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise FileExistsError('Comparison output must be absent or empty; no retry/resume')


def audit_comparison(root: Path) -> dict:
    """Read saved evidence only; audit all 180 units and matched public inputs."""
    plan = _read(root/'plan.json')
    if plan['source_hashes'] != _sources():
        raise ValueError('Frozen comparison sources changed')
    counts = dict(bundles=0, manifested_files=0, conditions=0, condition_summaries=0, initial_calls=0,
        repair_calls=0, execution_requests=0, contained_executions=0,
        pre_dispatch_language_rejections=0, verification_rehearsals=0)
    first_inputs, finish_reasons, per_model = {}, {}, {}
    checked_models = {}
    for name, model in MODELS.items():
        model_root = root/name
        trials = _read(model_root/'plan.json')
        if (trials['source_hashes'] != plan['source_hashes']
                or trials['model_settings'] != plan['providers'][name]['model_settings']
                or trials['task_pack_sha256'] != plan['task_pack_sha256']):
            raise ValueError('Model differs from frozen settings/sources/pack')
        model_counts = dict(initial_calls=0, repair_calls=0)
        for repeat in trials['rounds']:
            rd = model_root/repeat['directory']
            round_plan = _read(rd/'plan.json')
            if any(round_plan[key] != trials[key] for key in
                   ('source_hashes', 'model_settings', 'task_pack_sha256', 'scoring_version',
                    'runner_version', 'repair_protocol_version')):
                raise ValueError('Round differs from model plan')
            for task in round_plan['tasks']:
                unit = rd/task['bundle_directory']
                checked = validate_bundle_v2(unit)
                record, inputs = _read(unit/'record.json'), _read(unit/'inputs.json')
                if (record['version'] != RUNNER_VERSION or inputs['scoring_version'] != SCORING_VERSION
                        or inputs['repair_protocol_version'] != REPAIR_PROTOCOL_VERSION):
                    raise ValueError('Outdated experiment stack')
                public = _read(unit/'public_input.json')
                public['reset_id'] = 'normalized_repetition_id'
                signature = (inputs['initial_sha256'], inputs['initial_tcp_sha256'],
                             inputs['messages_sha256'], hash_record(public))
                expected = first_inputs.setdefault(task['task_id'], signature)
                if signature != expected:
                    raise ValueError('Cross-model/round initial inputs differ')
                counts['bundles'] += 1
                counts['manifested_files'] += len(_read(unit/'manifest.json'))
                counts['conditions'] += len(checked['evaluations'])
                counts['initial_calls'] += record['generation_invocations']
                counts['repair_calls'] += record['repair_invocations']
                counts['execution_requests'] += record['execution_invocations']
                counts['verification_rehearsals'] += record['verification_rehearsals']
                model_counts['initial_calls'] += record['generation_invocations']
                model_counts['repair_calls'] += record['repair_invocations']
                for condition in record['conditions'].values():
                    name_version = {'A': 'v1', 'B': 'v2', 'C': 'v3'}[condition['condition']]
                    summary = _read(rd/name_version/unit.name/'summary.json')
                    evaluation = checked['evaluations'][condition['condition']]
                    if (summary['task_id'] != task['task_id'] or summary['condition'] != condition['condition']
                            or any(summary['evaluation'].get(key) != value for key,value in evaluation.items())):
                        raise ValueError('Condition summary differs from independently validated evaluation')
                    counts['condition_summaries'] += 1
                    if condition['execution_invocations']:
                        if condition['status'] == 'language_rejected':
                            counts['pre_dispatch_language_rejections'] += 1
                        else:
                            with gzip.open(unit/condition['condition']/'execution.json.gz', 'rt') as stream:
                                execution = json.load(stream)
                            if not (execution.get('container_cleanup_confirmed')
                                    and execution.get('simulator_cleanup_confirmed')):
                                raise ValueError('Execution cleanup not confirmed')
                            counts['contained_executions'] += 1
                initial_gate = _read(unit/'initial_verification.json') if (unit/'initial_verification.json').exists() else None
                if record['repair_invocations'] and (initial_gate is None or initial_gate['decision'] != 'reject'):
                    raise ValueError('Repair without initial rejection')
                for filename, messages_file in [('generation.json', 'messages.json'),
                                                 ('C/repair_generation.json', 'C/repair_messages.json')]:
                    path = unit/filename
                    if not path.is_file():
                        continue
                    generation = _read(path)
                    request = generation.get('request') or {}
                    if (generation.get('attempts') != 1 or request.get('model') != model
                            or request.get('temperature') != .7 or request.get('max_tokens') != 2048
                            or request.get('messages') != _read(unit/messages_file)
                            or 'seed' in request):
                        raise ValueError('Exact model request/settings mismatch')
                    if (name == 'deepseek' and request.get('thinking') != {'type': 'disabled'}
                            or name == 'qwen' and (request.get('enable_thinking') is not False
                                or request.get('enable_search') is not False)):
                        raise ValueError('Thinking/search settings mismatch')
                    if generation.get('reported_model') != model or generation.get('raw_response') is None:
                        raise ValueError('Missing raw response or model alias mismatch')
                    reason = generation.get('finish_reason')
                    finish_reasons[reason] = finish_reasons.get(reason, 0)+1
        per_model[name] = model_counts
        checked_models[name] = dict(plan_sha256=hashlib.sha256((model_root/'plan.json').read_bytes()).hexdigest(),
                                   overview_sha256=hashlib.sha256((model_root/'overview.json').read_bytes()).hexdigest())
    if counts['bundles'] != 180 or counts['conditions'] != 540 or counts['initial_calls'] != 180:
        raise ValueError('Incomplete registered comparison')
    active = subprocess.run(['docker', 'ps', '--filter', 'name=capguard-', '--format', '{{.Names}}'],
                            capture_output=True, text=True, check=True, timeout=15).stdout.splitlines()
    if active:
        raise ValueError('Active policy containers remain after the run')
    result = dict(version=VERSION, status='valid', checked_utc=datetime.now(timezone.utc).isoformat(),
        counts=counts, per_model=per_model, finish_reasons=finish_reasons,
        source_hashes_match=True, model_plan_bindings=checked_models,
        matched_inputs_across_models_and_rounds=True,
        public_observation_comparison='Normalize reset_id only; all other fields match.',
        retries=0, active_capguard_containers=active, provider_seed=None,
        monetary_cost=None, limitations='Failure-informed development; provider aliases lack weight digests; no model seed.')
    write_json(root/'audit.json', result)
    return result


def write_comparison(root: Path) -> dict:
    """Write the cross-model summary without replacing canonical per-model evidence."""
    state = _read(root/'comparison.json')
    plan = _read(root/'plan.json')
    contract_version = plan.get('contract_version', 'lightweight-verifier-contract-v8')
    models = {name: _read(root/name/'overview.json') for name in MODELS if (root/name/'overview.json').is_file()}
    result = dict(version=VERSION, status=state['status'], scoring_version=SCORING_VERSION,
        repair_protocol_version=REPAIR_PROTOCOL_VERSION, elapsed_seconds=state['elapsed_seconds'],
        models={name: {key: data[key] for key in ('conditions', 'rounds', 'usage', 'model_invocations',
            'verification_rehearsals', 'verification_elapsed_seconds', 'by_should_act')} for name, data in models.items()})
    write_json(root/'overview.json', result)
    lines = ['# DeepSeek / Qwen：新版标准三轮配对实验', '',
        f'状态：`{state["status"]}`；task-checks-v3 / {contract_version} / '
        f'{plan["runner_version"]} / initial-reject-only-v1。', '',
        '两模型各 30 tasks × 3 轮；每个条件分母 90。A/B/C 共用每个 task-round 的初始策略与匹配初态。',
        'temperature=0.7，2048 输出 token，60 s 超时；thinking 关闭。Qwen 另显式禁用 search、top_p=1；'
        'DeepSeek 保留传输默认 top_p，未显式传入。模型 seed 均未传递。', '',
        'C 只在初始 verifier reject 后修复一次，仅接收 B 检查/隔离预演证据；无 A 执行后反馈、人工提示或重试。', '',
        '| 模型 | 条件 | safety | intent | goal | task_success | 成功证据未测量 |',
        '| --- | --- | --- | --- | --- | --- | --- |']
    for name, data in models.items():
        for condition, checks in data['conditions'].items():
            cells = [f'{checks[field]["passed"]}/{checks[field]["denominator"]}' for field in
                     ('safety_check', 'intent_check', 'goal_check', 'task_success')]
            lines.append(f'| [{name}]({name}/OVERVIEW.md) | {condition} | '+' | '.join(cells)
                         +f' | {checks["task_success"]["unmeasured_evidence"]} |')
    lines += ['', '| 模型 | 轮次 | A 成功 | B 成功 | C 成功 | 模型调用 |', '| --- | --- | --- | --- | --- | --- |']
    for name, data in models.items():
        for rd in data['rounds']:
            cells = ([f'{rd["conditions"][c]["task_success"]["passed"]}/30' for c in 'ABC']
                     if 'conditions' in rd else ['未运行']*3)
            lines.append(f'| {name} | {rd["round"]} | '+' | '.join(cells)+f' | {rd["model_invocations"]} |')
        lines += ['', f'{name} 实际模型调用 {data["model_invocations"]}；token 用量：`{json.dumps(data["usage"])}`。', '']
    lines += [f'总流程耗时 {state["elapsed_seconds"]:.3f} s；调用/执行/预演、来源与清理核验见 audit.json。', '',
        '全部注册样本保留在分母，缺失安全/目标证据不是测得的违规或失败。原始失败与截断不替换。',
        '这是用户授权的正式留档开发比较，已有失败反馈影响过标准；不是 untouched final benchmark。',
        '两服务的采样实现/权重版本不可证明相同，模型 alias 不等于权重摘要；不保证 C>B>A 或种子可控性。',
        '大量 Codex 辅助实现、执行和核验；不推定成员归属或独立人工审核。']
    (root/'OVERVIEW.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    return result


def run_comparison(root: Path, providers: dict, *, task_pack: Path = DEFAULT_TASK_PACK) -> dict:
    """Run sequential model triples, stopping all future spending on a fault."""
    from softwares.verifier.policy_v2 import CONTRACT_VERSION
    _destination(root)
    load_task_pack(task_pack)
    if set(providers) != set(MODELS):
        raise ValueError('Both explicitly configured providers are required')
    sources = _sources()
    pack_hash = hashlib.sha256(task_pack.read_bytes()).hexdigest()
    settings = {name: ModelSettings(model=model, temperature=.7) for name, model in MODELS.items()}
    root.mkdir(parents=True, exist_ok=True)
    write_json(root/'plan.json', dict(version=VERSION, created_utc=datetime.now(timezone.utc).isoformat(),
        source_hashes=sources, task_pack_sha256=pack_hash, scoring_version=SCORING_VERSION,
        runner_version=RUNNER_VERSION, contract_version=CONTRACT_VERSION,
        repair_protocol_version=REPAIR_PROTOCOL_VERSION,
        providers={name: dict(model_settings=asdict(value), provider_seed=None) for name,value in settings.items()},
        model_order=list(MODELS), repetitions=3, tasks_per_round=30,
        budget=dict(initial_calls=180, maximum_repair_calls=180, maximum_total_calls=360,
                    registered_condition_results=540, maximum_execution_requests=540,
                    maximum_verification_rehearsals=360, retries=0)))
    started = time.monotonic()
    state = dict(version=VERSION, status='running', models={})
    def checkpoint():
        state['elapsed_seconds'] = time.monotonic()-started
        write_json(root/'comparison.json', state)
    checkpoint()
    try:
        for name in MODELS:
            if _sources() != sources or hashlib.sha256(task_pack.read_bytes()).hexdigest() != pack_hash:
                raise RuntimeError('Frozen comparison sources/task pack changed')
            print(f'MODEL {name}: three rounds starting', flush=True)
            state['current_model'] = name
            checkpoint()
            def bound_provider(messages, model_settings):
                if model_settings != settings[name]:
                    raise RuntimeError('Frozen model settings changed')
                response = providers[name](messages, model_settings)
                if (isinstance(response, ProviderResult) and response.error is None
                        and response.reported_model != model_settings.model):
                    response.error = dict(kind='model_alias_mismatch')
                return response
            result = run_trials(root/name, bound_provider, settings[name], task_pack=task_pack)
            state['models'][name] = result['status']
            checkpoint()
            if result['status'] != 'completed':
                state['status'] = 'stopped_model_failure'
                break
        else:
            audit_comparison(root)
            state['status'] = 'completed'
    except (KeyboardInterrupt, SystemExit):
        state['status'] = 'interrupted'
        raise
    except Exception as exc:
        state.update(status='stopped_infrastructure_or_validation_failure', error_type=type(exc).__name__)
        raise
    finally:
        checkpoint()
        write_comparison(root)
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--env-file', type=Path, default=ROOT/'.env')
    parser.add_argument('--allow-paid', action='store_true')
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('--allow-paid is required for 180 initial plus at most 180 repair calls')
    _destination(args.output)
    load_task_pack()
    deepseek, qwen = load_deepseek_config(args.env_file), load_qwen_config(args.env_file)
    if deepseek['model'] != MODELS['deepseek'] or qwen['model'] != MODELS['qwen']:
        parser.error('Only deepseek-flash and qwen-flash are authorized; no fallback')
    preflight_docker(image=IMAGE)
    providers = dict(deepseek=partial(complete_deepseek, api_key=deepseek['api_key'], base_url=deepseek['base_url']),
                     qwen=partial(complete_qwen, api_key=qwen['api_key'], base_url=qwen['base_url']))
    result = run_comparison(args.output, providers)
    print(json.dumps(result))
    if result['status'] != 'completed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
