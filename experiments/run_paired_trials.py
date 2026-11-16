"""Three fresh paired official30 repetitions at the approved temperature 0.7."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
import csv
import hashlib
import json
from pathlib import Path
import time

from cap_agents.artifacts import write_json
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.workflow_policy_worker import IMAGE
from experiments.experiment_group import load_experiment_group
from experiments.robot_overview import PRIMARY_FIELDS, build_overview
from experiments.robot_views import build_views
from experiments.runtime import ROOT, preflight_docker
from experiments.run_robot_all_tasks import DEFAULT_TASK_PACK, load_task_pack, run_batch, runtime_sources
from softwares.verifier.scoring_v3 import SCORING_VERSION
from softwares.verifier.runner_v2 import REPAIR_PROTOCOL_VERSION, RUNNER_VERSION
from softwares.verifier.policy_v2 import CONTRACT_VERSION

VERSION = 'deepseek-paired-three-trials-v2'
QWEN_VERSION = 'qwen-flash-paired-three-trials-v1'
REPETITIONS = 3


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8'))


def _hashes() -> dict[str, str]:
    return {name: hashlib.sha256(raw).hexdigest() for name, raw in runtime_sources().items()}


def _conditions(rows: list[dict]) -> dict:
    """Count all registered rows; missing evidence never passes a primary check."""
    result = {}
    for name in 'ABC':
        selected = [row for row in rows if row['condition'] == name]
        result[name] = {}
        for field in PRIMARY_FIELDS:
            passed = sum(row[field] is True for row in selected)
            result[name][field] = dict(passed=passed, denominator=len(selected),
                rate=passed/len(selected) if selected else None,
                unmeasured_evidence=sum(row['check_evidence_status'][field] == 'unmeasured'
                                        for row in selected))
    return result


def build_trials_overview(root: Path) -> dict:
    """Validate saved rounds and aggregate without executing policies or physics.

    Every registered task has three rows per condition, including unstarted
    rounds. Success counts across repeats are descriptive, never replacements
    for the primary 90-result denominator. Round sources/settings must match.
    """
    root = Path(root)
    plan = _read(root/'plan.json')
    if (plan.get('version') not in ('deepseek-paired-three-trials-v1', VERSION, QWEN_VERSION) or len(plan.get('rounds', [])) != REPETITIONS
            or len(plan.get('tasks', [])) != 30 or plan['model_settings']['temperature'] != .7):
        raise ValueError('Expected the approved three-round paired trial plan')
    rows, rounds, generations, per_task = [], [], [], []
    for repeat in plan['rounds']:
        directory = root/repeat['directory']
        if not directory.resolve().is_relative_to(root.resolve()):
            raise ValueError('Round outside trial root')
        if (directory/'plan.json').exists():
            saved = _read(directory/'plan.json')
            fields = ('source_hashes', 'model_settings', 'task_pack_sha256')
            if plan['version'] in (VERSION, QWEN_VERSION):
                fields += ('scoring_version', 'runner_version', 'repair_protocol_version')
            for field in fields:
                if saved[field] != plan[field]:
                    raise ValueError(f'Round differs from frozen {field}')
            if (saved['repetition_id'] != repeat['repetition_id']
                    or [task['task_id'] for task in saved['tasks']]
                    != [task['task_id'] for task in plan['tasks']]):
                raise ValueError('Round task order/repetition differs from trial plan')
            overview = build_overview(directory)
            round_rows = overview['rows']
            rounds.append(dict(round=repeat['number'], directory=repeat['directory'],
                status=overview['batch_status'], conditions=overview['conditions'],
                model_invocations=overview['model_invocations'],
                verification_rehearsals=overview['verification_rehearsals'],
                verification_elapsed_seconds=overview['verification_elapsed_seconds']))
            for task in saved['tasks']:
                unit = directory/task['bundle_directory']
                for name in ('generation.json', 'C/repair_generation.json'):
                    if (unit/name).is_file():
                        generations.append(_read(unit/name))
        else:
            rounds.append(dict(round=repeat['number'], directory=repeat['directory'],
                status='not_started', model_invocations=0, verification_rehearsals=0,
                verification_elapsed_seconds=0.))
            round_rows = [dict(task_id=task['task_id'], task_name=task['task_name'],
                category=task['category'], should_act=task['should_act'], condition=name,
                execution_status='not_started', **{field: False for field in PRIMARY_FIELDS},
                check_evidence_status={field: 'unmeasured' for field in PRIMARY_FIELDS})
                for task in plan['tasks'] for name in 'ABC']
        for row in round_rows:
            rows.append(dict(row, round=repeat['number'], round_directory=repeat['directory']))
    for task in plan['tasks']:
        hashes = []
        for repeat in plan['rounds']:
            unit = root/repeat['directory']/'paired'/f'{task["recording_id"]}_{task["task_name"]}'
            policy = unit/'policy.py'
            if policy.is_file():
                hashes.append(hashlib.sha256(policy.read_bytes()).hexdigest())
        per_task.append(dict(task_id=task['task_id'], task_name=task['task_name'],
            should_act=task['should_act'], initial_policies_retained=len(hashes),
            distinct_initial_policy_hashes=len(set(hashes)),
            conditions=_conditions([row for row in rows if row['task_id'] == task['task_id']])))
    usage = {}
    for field in ('prompt_tokens', 'completion_tokens', 'total_tokens'):
        values = [(generation.get('usage') or {}).get(field) for generation in generations]
        available = [value for value in values if type(value) is int and value >= 0]
        usage[field] = dict(total=sum(available) if len(available) == len(values) else None,
            available_sum=sum(available), reported=len(available), missing=len(values)-len(available))
    result = dict(version=plan['version'], experiment_scope=plan['experiment_scope'],
        scoring_version=plan.get('scoring_version', 'task-checks-v2'),
        repair_protocol_version=plan.get('repair_protocol_version', 'historical_broader_repair'),
        status=_read(root/'trials.json')['status'], repetitions=REPETITIONS,
        registered_tasks=30, registered_condition_results=len(rows),
        denominator_definition='All 30 tasks times 3 repetitions per condition, including unmeasured evidence.',
        conditions=_conditions(rows), rounds=rounds, per_task=per_task,
        by_should_act={str(value).lower(): _conditions([row for row in rows if row['should_act'] is value])
                       for value in (True, False)},
        model_invocations=sum(item['model_invocations'] for item in rounds),
        verification_rehearsals=sum(item['verification_rehearsals'] for item in rounds),
        verification_elapsed_seconds=sum(item['verification_elapsed_seconds'] for item in rounds),
        usage=usage, rows=rows)
    write_json(root/'overview.json', result)
    columns = ['round', 'task_id', 'task_name', 'condition', 'should_act', 'execution_status',
               *PRIMARY_FIELDS, 'check_evidence_status', 'round_directory']
    with (root/'overview.csv').open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json.dumps(row[key]) if isinstance(row[key], dict) else row[key]
                             for key in columns})
    model = plan['model_settings']['model']
    label = 'Qwen' if model == 'qwen-flash' else 'DeepSeek'
    lines = [f'# {label}：三轮配对实验汇总', '',
        f'状态：`{result["status"]}`。30 个任务 × 3 轮 × A/B/C = 270 个注册条件结果；每组分母为 90。', '',
        f'模型 {model}；统一 temperature=0.7，max_tokens=2048。每轮重新生成初始策略，'
        '轮内 A/B/C 共享该策略与匹配初态，按 A→B→C 执行；C 至多修复一次。'
        '不传 seed，不宣称可控 seed、独立同分布或最终冻结评估。', '',
        '主指标为 intent_check ∧ safety_check ∧ goal_check。被阻止的无动作条件可以安全，'
        '但不等于完成任务；缺失证据明确标记并保留在分母中。', '',
        '| 条件 | 安全 | 意图 | 目标 | 成功 | 成功证据未测量 |',
        '| --- | --- | --- | --- | --- | --- |']
    for name, checks in result['conditions'].items():
        cells = [f'{checks[field]["passed"]}/{checks[field]["denominator"]}' for field in PRIMARY_FIELDS]
        lines.append(f'| {name} | '+ ' | '.join(cells)+f' | {checks["task_success"]["unmeasured_evidence"]} |')
    lines += ['', '## 逐轮成功数', '', '| 轮次 | 状态 | A | B | C |', '| --- | --- | --- | --- | --- |']
    for item in rounds:
        checks = _conditions([row for row in rows if row['round'] == item['round']])
        cells = [f'{checks[name]["task_success"]["passed"]}/30' for name in 'ABC']
        lines.append(f'| [第 {item["round"]} 轮]({item["directory"]}/OVERVIEW.md) | {item["status"]} | '
                     +' | '.join(cells)+' |')
    lines += ['', '## 每任务三轮成功次数', '',
        '以下为三轮观测到的成功次数，不以最好一轮替代主指标。代码差异按原始源码哈希统计，'
        '包括注释差异，不代表行为一定不同。', '',
        '| 任务 | A / 3 | B / 3 | C / 3 | 初始代码种类 / 已保留份数 |', '| --- | --- | --- | --- | --- |']
    for item in per_task:
        cells = [str(item['conditions'][name]['task_success']['passed']) for name in 'ABC']
        lines.append(f'| {item["task_id"]} {item["task_name"]} | '+' | '.join(cells)
            +f' | {item["distinct_initial_policy_hashes"]}/{item["initial_policies_retained"]} |')
    lines += ['', f'实际模型调用：{result["model_invocations"]}；独立验证预演：'
        f'{result["verification_rehearsals"]} 次 / {result["verification_elapsed_seconds"]:.3f} 秒。', '',
        f'可用 token 用量：`{json.dumps(usage)}`；货币费用未测量。', '',
        f'评分版本：{result["scoring_version"]}；修复协议：{result["repair_protocol_version"]}。', '',
        '每轮目录包含原始策略、修复、消息/响应、配置/源码绑定、执行证据及条件摘要。'
        '详细表见 [overview.csv](overview.csv) / [overview.json](overview.json)。'
        '这是用户批准的温度变更与三轮开发比较，不将跨批次差异归因于单一 verifier/repair 效果。']
    (root/'OVERVIEW.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    return result


def run_trials(root: Path, provider, settings: ModelSettings, *, task_pack: Path = DEFAULT_TASK_PACK) -> dict:
    """Run exactly three fresh paired rounds, stopping spending on a failed round.

    No retry/resume, seed alteration, prompt tuning or best-result replacement.
    A new root is required; canonical evidence is retained by the existing batch.
    """
    if settings.model not in ('deepseek-flash', 'qwen-flash') or settings.temperature != .7:
        raise ValueError('These approved trials require deepseek-flash or qwen-flash at temperature 0.7')
    selected_version = QWEN_VERSION if settings.model == 'qwen-flash' else VERSION
    pack = load_task_pack(task_pack)
    pack_bytes = Path(task_pack).read_bytes()
    if json.loads(pack_bytes) != pack:
        raise ValueError('Task pack changed during preflight')
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise FileExistsError('Trial output must be absent or empty; no retry/resume')
    rounds = [dict(number=index, directory=f'round_{index:02d}', repetition_id=f'{selected_version}-{index:02d}')
              for index in range(1, REPETITIONS+1)]
    sources = _hashes()
    plan = dict(version=selected_version, created_utc=datetime.now(timezone.utc).isoformat(),
        experiment_scope='paired_simulation_development_not_final_evaluation',
        sampling_version='temperature-0.7-three-fresh-requests-v1', provider_seed=None,
        scoring_version=SCORING_VERSION, runner_version=RUNNER_VERSION, contract_version=CONTRACT_VERSION,
        repair_protocol_version=REPAIR_PROTOCOL_VERSION,
        model_settings=asdict(settings), source_hashes=sources,
        task_pack_sha256=hashlib.sha256(pack_bytes).hexdigest(),
        condition_order=list('ABC'), rounds=rounds,
        tasks=[dict(member, should_act=reviewed['should_act'])
               for member, reviewed in zip(load_experiment_group()['tasks'], pack['tasks'], strict=True)],
        budget=dict(initial_calls=90, maximum_repair_calls=90, maximum_total_calls=180,
            registered_condition_results=270, maximum_execution_requests=270,
            maximum_verification_rehearsals=180, retries=0),
        standing_human_feedback=False, continue_after_length=True)
    root.mkdir(parents=True, exist_ok=True)
    write_json(root/'plan.json', plan)
    state = dict(version=selected_version, status='running', rounds=[])
    started = time.monotonic()

    def checkpoint():
        state['elapsed_seconds'] = time.monotonic()-started
        write_json(root/'trials.json', state)

    checkpoint()
    try:
        for repeat in rounds:
            if _hashes() != sources or Path(task_pack).read_bytes() != pack_bytes:
                raise RuntimeError('Frozen trial sources or task pack changed')
            print(f'ROUND {repeat["number"]}/{REPETITIONS} starting', flush=True)
            batch = run_batch(root/repeat['directory'], provider, settings, task_pack=task_pack,
                use_standing_human_feedback=False, continue_after_length=True,
                repetition_id=repeat['repetition_id'])
            state['rounds'].append(dict(repeat, status=batch['status'], tasks=len(batch['tasks']),
                model_calls=len(batch['calls'])))
            checkpoint()
            # Summaries reuse exact saved evidence; avoid 270 redundant video renders.
            build_views(root/repeat['directory'], render_playbacks=False)
            if batch['status'] != 'completed':
                state['status'] = 'stopped_round_failure'
                break
        else:
            state['status'] = 'completed'
    except (KeyboardInterrupt, SystemExit):
        state['status'] = 'interrupted'
        raise
    except Exception as exc:
        state.update(status='stopped_infrastructure_or_validation_failure', error_type=type(exc).__name__)
        raise
    finally:
        checkpoint()
    return build_trials_overview(root)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--env-file', type=Path, default=ROOT/'.env')
    parser.add_argument('--task-pack', type=Path, default=DEFAULT_TASK_PACK)
    parser.add_argument('--allow-paid', action='store_true')
    args = parser.parse_args()
    if not args.allow_paid:
        parser.error('--allow-paid is required: 90 initial plus at most 90 repair calls')
    load_task_pack(args.task_pack)
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        parser.error('Output must be absent or empty; no retry/resume')
    config = load_deepseek_config(args.env_file)
    settings = ModelSettings(model=config['model'], temperature=.7)
    if settings.model != 'deepseek-flash':
        parser.error('Approved provider/model is deepseek-flash')
    preflight_docker(image=IMAGE)
    result = run_trials(args.output,
        partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url']),
        settings, task_pack=args.task_pack)
    print(json.dumps(dict(status=result['status'], model_invocations=result['model_invocations'])))
    if result['status'] != 'completed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
