"""Latest lightweight-v2 official30 batch; reviewed inputs required, no retry/resume."""
import argparse
from copy import deepcopy
from dataclasses import asdict
from datetime import datetime, timezone
from functools import partial
import gzip
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from cap_agents.artifacts import write_json, write_source_delta
from cap_agents.candidate_contracts import generation_prompt
from cap_agents.llm_provider import ModelSettings, complete_deepseek, load_deepseek_config
from cap_agents.workflow_policy_worker import IMAGE
from experiments.baseline_contracts import SCORING_V5
from experiments.experiment_group import load_experiment_group
from experiments.runtime import ROOT, preflight_docker

CONDITIONS = {'v1': 'A', 'v2': 'B', 'v3': 'C'}
DEFAULT_TASK_PACK = ROOT/'benchmarks/lightweight_tasks.v5.json'
TASK_PACK_VERSION = 'lightweight-task-pack-v5'
BATCH_VERSION = 'robot-all-tasks-lightweight-v8'


def _runtime_sources(extra: list[Path]) -> dict[str, bytes]:
    paths = []
    for folder in ('cap_agents', 'experiments', 'simulate_lab', 'hardwares', 'softwares'):
        for directory, subdirectories, filenames in os.walk(ROOT/folder):
            # Prune before descent: filtering files after rglob still visits archives.
            subdirectories[:] = [name for name in subdirectories if name.casefold() != 'archived']
            paths.extend(Path(directory)/name for name in filenames
                         if name.endswith('.py') and not name.startswith('test_'))
    paths += extra + [ROOT/'pyproject.toml', ROOT/'uv.lock',
              ROOT/'benchmarks/tasks.draft-v1.json', ROOT/'benchmarks/scenes.candidate-v1.json',
              ROOT/'benchmarks/experiment_group.v1.json', ROOT/'containers/workflow/Dockerfile',
              ROOT/'containers/workflow/requirements.txt']
    paths += list((ROOT/'docs/reviews/M14_M15_review_v1').glob('*.json'))
    if any(any(part.casefold() == 'archived' for part in path.parts)
           or any(part.casefold() == 'archived' for part in path.resolve().parts)
           for path in paths):
        raise PermissionError('Default source capture must not read archived directories')
    return {str(path.relative_to(ROOT)): path.read_bytes() for path in paths}


def runtime_sources() -> dict[str, bytes]:
    """Capture latest runtime inputs and the materialized v2 prompt, never secrets."""
    from softwares.verifier.policy_v2 import API_VERSION, GENERATION_PROMPT_PATH
    from softwares.verifier.runner_v2 import REPAIR_PROMPT_PATH as repair_path
    from prompts.render_candidate_v17 import REGISTRY_PATH, TEMPLATE_PATH
    return _runtime_sources([GENERATION_PROMPT_PATH, generation_prompt(API_VERSION)[1],
                             ROOT/'softwares/verifier/CONTRACT_V18.md', repair_path,
                             REGISTRY_PATH, TEMPLATE_PATH, ROOT/'prompts/render_candidate_v17.py'])


def legacy_runtime_sources() -> dict[str, bytes]:
    """Retired entry point; reject before reading inputs or calling a provider."""
    raise ValueError('Archived experiment settings cannot start new calls; use the current reviewed entry point')


def load_task_pack(path: Path = DEFAULT_TASK_PACK) -> dict:
    """Require the current versioned descriptors/labels/coverage for all 30 tasks.

    Provenance records the caller's explicit review assertion; this parser does
    not create labels or claim that machine validation establishes human review.
    """
    from softwares.verifier.policy_v2 import RULES_VERSION, SETUP_VERSION
    from softwares.verifier.request_v2 import validate_request
    try:
        pack = json.loads(Path(path).read_text(encoding='utf-8'))
    except FileNotFoundError as exc:
        raise ValueError(f'Reviewed lightweight-v2 task pack is required: {path}; '
                         'no model calls or simulation may start without it') from exc
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f'Invalid lightweight-v2 task pack: {path}') from exc
    except OSError as exc:
        raise ValueError(f'Cannot read reviewed lightweight-v2 task pack: {path}') from exc
    group = load_experiment_group()
    if (type(pack) is not dict or set(pack) != {'version', 'rules_version', 'setup_revision', 'group_version', 'tasks'}
            or pack.get('version') != TASK_PACK_VERSION or pack.get('rules_version') != RULES_VERSION
            or pack.get('setup_revision') != SETUP_VERSION or pack.get('group_version') != group['version']
            or type(pack.get('tasks')) is not list or len(pack['tasks']) != 30):
        raise ValueError('Expected a reviewed v5 pack for the current rules/setup and official30 group')
    for member, reviewed in zip(group['tasks'], pack['tasks']):
        if (type(reviewed) is not dict or set(reviewed) != {
                'task_id', 'recording_id', 'request', 'should_act', 'path_covered', 'provenance'}
                or reviewed['task_id'] != member['task_id'] or reviewed['recording_id'] != member['recording_id']
                or type(reviewed['should_act']) is not bool or type(reviewed['path_covered']) is not bool):
            raise ValueError('V2 pack must cover all official30 IDs in order with explicit Boolean labels/coverage')
        validate_request(reviewed['request'])
        provenance = reviewed['provenance']
        if (type(provenance) is not dict or set(provenance) != {'status', 'reviewer', 'reference', 'reviewed_fields'}
                or provenance.get('status') != 'reviewed'
                or any(type(provenance.get(key)) is not str or not provenance[key].strip()
                       for key in ('reviewer', 'reference'))
                or type(provenance.get('reviewed_fields')) is not list
                or any(type(field) is not str for field in provenance['reviewed_fields'])
                or sorted(provenance['reviewed_fields']) != ['path_covered', 'request', 'should_act']):
            raise ValueError('Every request, should_act and path_covered needs explicit review provenance')
    return pack


def _setup_failure(directory: Path, record: dict) -> bool:
    """Stop further spending on known setup/provider failures, not policy failures."""
    if record['status'] in ('generation_error', 'infrastructure_error', 'pairing_error', 'interrupted'):
        return True
    for path in (directory/'initial_verification.json', directory/'C/repair_verification.json'):
        if path.exists() and json.loads(path.read_text()).get('status') == 'verifier_error':
            return True
    for condition in record.get('conditions', {}).values():
        if condition['status'] in ('repair_generation_error', 'pairing_error', 'pairing_not_attempted',
                                   'infrastructure_error'):
            return True
        execution_file = condition.get('execution_file')
        if condition['status'] == 'execution_error':
            if not execution_file:
                return True
            with gzip.open(directory/condition['condition']/execution_file, 'rt') as stream:
                execution = json.load(stream)
            # A rejected parent request is retained policy evidence. An
            # unexplained executor failure must not trigger more paid tasks.
            if (execution.get('terminal_request') is None
                    or execution.get('container_cleanup_confirmed') is not True
                    or execution.get('simulator_cleanup_confirmed') is not True):
                return True
    return False


def _length_failure_only(directory: Path, record: dict) -> bool:
    """Recognize retained output truncation without masking another stop cause."""
    normalized, failures = deepcopy(record), []
    if record['status'] == 'generation_error':
        failures.append(directory/'generation.json')
        normalized['status'] = 'response_rejected'
    for name, condition in normalized.get('conditions', {}).items():
        if condition['status'] == 'repair_generation_error':
            failures.append(directory/name/'repair_generation.json')
            condition['status'] = 'repair_response_rejected'
    if not failures:
        return False
    for path in failures:
        generation = json.loads(path.read_text())
        if (generation.get('error') != {'kind':'incomplete_generation','finish_reason':'length'}
                or generation.get('finish_reason') != 'length'):
            return False
    return (normalized['status'] not in ('setup_error','verifier_error','execution_setup_error')
            and not _setup_failure(directory, normalized))


def run_legacy_batch(directory: Path, provider, settings: ModelSettings) -> dict:
    """Retired entry point; reject before reading inputs or calling a provider."""
    raise ValueError('Archived experiment settings cannot start new calls; use the current reviewed entry point')


def check_batch_destination(directory: Path, *, preserve_connectivity_records: bool = False) -> None:
    """Allow prior API probes only when explicitly selected; never overwrite runs."""
    if not directory.exists():
        return
    if preserve_connectivity_records:
        if directory.is_dir() and not directory.is_symlink():
            entries = list(directory.iterdir())
            if not entries or (len(entries) == 1 and entries[0].name == 'api_connectivity'
                               and entries[0].is_dir() and not entries[0].is_symlink()):
                return
        raise FileExistsError(f'Output already contains experiment data: {directory}')
    if not directory.is_dir() or any(directory.iterdir()):
        raise FileExistsError(f'Output must be absent or empty: {directory}')


def run_batch(directory: Path, provider, settings: ModelSettings, *, task_pack: Path = DEFAULT_TASK_PACK,
              use_standing_human_feedback: bool = False, continue_after_length: bool = False,
              task_ids: tuple[str, ...] | None = None, repetition_id: str | None = None,
              preserve_connectivity_records: bool = False) -> dict:
    """Run the current v3/reject-only batch after reviewed inputs pass preflight."""
    if (type(use_standing_human_feedback) is not bool or type(continue_after_length) is not bool
            or type(preserve_connectivity_records) is not bool):
        raise ValueError('Batch protocol switches must be explicit Booleans')
    if use_standing_human_feedback:
        raise ValueError('The current reject-only protocol does not accept standing human feedback')
    if repetition_id is not None and (type(repetition_id) is not str or not repetition_id.strip()):
        raise ValueError('Repetition ID must be a nonempty string')
    repetition_id = repetition_id if repetition_id is not None else BATCH_VERSION+'-01'
    pack = load_task_pack(task_pack)
    known_ids = {task['task_id'] for task in pack['tasks']}
    if task_ids is not None and (type(task_ids) is not tuple or not task_ids
            or any(type(task_id) is not str or task_id not in known_ids for task_id in task_ids)
            or len(set(task_ids)) != len(task_ids)):
        raise ValueError('Task subset must contain unique IDs from the current reviewed official30 pack')
    pack_bytes = Path(task_pack).read_bytes()
    if json.loads(pack_bytes) != pack:
        raise ValueError('Reviewed task pack changed during preflight')
    check_batch_destination(directory, preserve_connectivity_records=preserve_connectivity_records)
    from softwares.verifier.policy_v2 import (
        API_VERSION, CONTRACT_VERSION, GENERATION_PROMPT_PATH, PROMPT_VERSION, RULES_VERSION, SETUP_VERSION,
        MOTION_PROFILE, evaluation_inputs_v2)
    from softwares.verifier.replay_v2 import validate_bundle_v2
    from softwares.verifier.runner_v2 import (
        REPAIR_FEEDBACK_VERSION, RUNNER_VERSION, REPAIR_PROTOCOL_VERSION,
        REPAIR_REQUIREMENTS_VERSION, run_conditions_v2,
    )
    from softwares.verifier.scoring_v3 import SCORING_VERSION
    group = load_experiment_group()
    members = [member for member in group['tasks'] if task_ids is None or member['task_id'] in task_ids]
    reviewed_by_id = {task['task_id']: task for task in pack['tasks']}
    _, data = evaluation_inputs_v2()
    sources = runtime_sources()
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True,
                              text=True, check=True, timeout=5).stdout.strip()
    planned = []
    for member in members:
        reviewed = reviewed_by_id[member['task_id']]
        planned.append(dict(member, bundle_directory=f'paired/{member["recording_id"]}_{member["task_name"]}',
            public_request=reviewed['request'], should_act=reviewed['should_act'],
            path_covered=reviewed['path_covered'], provenance=reviewed['provenance']))
    task_count = len(planned)
    directory.mkdir(parents=True, exist_ok=True)
    for name in CONDITIONS:
        (directory/name).mkdir()
    plan = dict(version=BATCH_VERSION, created_utc=datetime.now(timezone.utc).isoformat(),
        experiment_scope='paired_simulation_development_not_final_evaluation',
        group_version=group['version'], conditions=CONDITIONS, condition_order=['A', 'B', 'C'],
        repetitions_per_task=1, repetition_id=repetition_id,
        reset_design='One fixed layout/seed per task; matched independent execution resets.',
        runner_version=RUNNER_VERSION, contract_version=CONTRACT_VERSION,
        api_version=API_VERSION, prompt_version=PROMPT_VERSION, rules_version=RULES_VERSION,
        repair_feedback_version=REPAIR_FEEDBACK_VERSION,
        task_failure_feedback_version=None, repair_protocol_version=REPAIR_PROTOCOL_VERSION,
        repair_requirements_version=REPAIR_REQUIREMENTS_VERSION,
        verification_rehearsal_version='isolated-physics-preflight-v1',
        human_feedback_version=None,
        continue_after_length=continue_after_length,
        scoring_version=SCORING_VERSION, literal_goal_scoring=SCORING_V5, setup_revision=SETUP_VERSION,
        geometry_setup_revision=data.get('lightweight_geometry_revision', data['setup_revision']),
        base_geometry_setup_revision=data['setup_revision'], image=IMAGE, motion_profile=MOTION_PROFILE,
        generation_prompt_path=str(GENERATION_PROMPT_PATH.relative_to(ROOT)),
        generation_prompt_sha256=hashlib.sha256(GENERATION_PROMPT_PATH.read_bytes()).hexdigest(),
        task_pack_file='task-pack.json', task_pack_sha256=hashlib.sha256(pack_bytes).hexdigest(),
        safety_information='identical_system_prompt_and_public_observations_for_A_B_C',
        code_checking='deterministic_workflow_no_llm_or_agent',
        model_settings=asdict(settings), source_revision=revision,
        source_hashes={name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()},
        source_archive='source.zip', runtime=dict(python=platform.python_version(),
            packages={name: version(name) for name in ('numpy', 'pybullet')}),
        budget=dict(initial_calls=task_count, maximum_repair_calls=task_count, maximum_total_calls=2*task_count,
                    maximum_executions=3*task_count, maximum_verification_rehearsals=2*task_count,
                    maximum_output_tokens=2*task_count*settings.max_tokens,
                    retries=0, input_tokens=None, monetary_cost=None), tasks=planned)
    write_json(directory/'plan.json', plan)
    (directory/'task-pack.json').write_bytes(pack_bytes)
    write_source_delta(directory/'source.zip', sources, revision, root=ROOT)
    batch = dict(version=BATCH_VERSION, status='running', calls=[], tasks=[],
                 planned_tasks=task_count, maximum_calls=plan['budget']['maximum_total_calls'])
    started = time.monotonic()

    def checkpoint():
        batch['elapsed_seconds'] = time.monotonic()-started
        write_json(directory/'batch.json', batch)

    checkpoint()
    try:
        for member in planned:
            task_id, unit = member['task_id'], directory/member['bundle_directory']
            unit_calls = 0

            def bounded_provider(messages, model_settings):
                nonlocal unit_calls
                if unit_calls >= 2 or len(batch['calls']) >= plan['budget']['maximum_total_calls']:
                    raise RuntimeError('Batch call allowance exhausted')
                if (asdict(model_settings) != plan['model_settings'] or runtime_sources() != sources
                        or Path(task_pack).read_bytes() != pack_bytes):
                    raise RuntimeError('Frozen source, reviewed task pack or model settings changed')
                reservation = dict(task_id=task_id, phase='initial' if unit_calls == 0 else 'repair',
                    status='reserved', call_number=len(batch['calls'])+1)
                unit_calls += 1
                batch['calls'].append(reservation)
                checkpoint()
                try:
                    response = provider(messages, model_settings)
                except Exception as exc:
                    reservation.update(status='provider_exception', error_type=type(exc).__name__)
                    checkpoint()
                    raise
                reservation['status'] = 'returned'
                checkpoint()
                return response

            print(f'[{len(batch["tasks"])+1:02d}/{task_count}] {task_id}: {BATCH_VERSION} starting', flush=True)
            record = run_conditions_v2(unit, data, task_id, member['public_request'], bounded_provider,
                settings, should_act=member['should_act'], path_covered=member['path_covered'],
                repetition_id=repetition_id)
            for name, condition in CONDITIONS.items():
                target = Path('..')/'paired'/unit.name
                if condition in record.get('conditions', {}):
                    target /= condition
                (directory/name/unit.name).symlink_to(target, target_is_directory=True)
            summary = dict(task_id=task_id, bundle_directory=member['bundle_directory'], status=record['status'],
                generation_invocations=record['generation_invocations'], repair_invocations=record['repair_invocations'],
                execution_invocations=record['execution_invocations'],
                verification_rehearsals=record.get('verification_rehearsals'),
                verification_elapsed_seconds=record.get('verification_elapsed_seconds'))
            batch['tasks'].append(summary)
            checkpoint()
            validate_bundle_v2(unit)
            summary['evidence_validated'] = True
            checkpoint()
            print(json.dumps(dict(task_id=task_id, status=record['status'])), flush=True)
            if continue_after_length and _length_failure_only(unit, record):
                summary['retained_length_failure'] = True
                checkpoint()
                continue
            if (record['status'] in ('setup_error', 'verifier_error', 'execution_setup_error')
                    or _setup_failure(unit, record)):
                batch['status'] = 'stopped_provider_or_setup_failure'
                break
        else:
            batch['status'] = 'completed'
    except (KeyboardInterrupt, SystemExit):
        batch['status'] = 'interrupted'
        raise
    except Exception as exc:
        batch.update(status='stopped_infrastructure_or_validation_failure', error={'type': type(exc).__name__})
        raise
    finally:
        checkpoint()
    return batch


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--env-file', type=Path, default=ROOT/'.env')
    parser.add_argument('--task-pack', type=Path, default=DEFAULT_TASK_PACK,
                        help='Reviewed current-v2 public requests, action labels and path-coverage provenance')
    parser.add_argument('--allow-paid', action='store_true')
    parser.add_argument('--tasks', nargs='+', help='Explicit reviewed task subset; default is all official30')
    parser.add_argument('--standing-human-feedback', action='store_true',
                        help=argparse.SUPPRESS)
    parser.add_argument('--continue-after-length', action='store_true',
                        help='Retain fixed-budget length failures and continue unstarted tasks without retries')
    args = parser.parse_args()
    if args.standing_human_feedback:
        parser.error('The current reject-only protocol does not accept standing human feedback')
    if not args.allow_paid:
        parser.error('--allow-paid is required for up to 30 initial and 30 eligible repair calls')
    try:
        reviewed = load_task_pack(args.task_pack)
        if args.tasks and (len(set(args.tasks)) != len(args.tasks)
                or not set(args.tasks) <= {task['task_id'] for task in reviewed['tasks']}):
            raise ValueError('--tasks must contain unique reviewed official30 IDs')
    except ValueError as exc:
        parser.error(str(exc))
    if args.output.exists() and (not args.output.is_dir() or any(args.output.iterdir())):
        parser.error('Output must be absent or empty; retry/resume is not supported')
    config = load_deepseek_config(args.env_file)
    if config['model'] != 'deepseek-flash':
        parser.error('Expected current deepseek-flash model; no legacy model fallback')
    preflight_docker(image=IMAGE)
    try:
        batch = run_batch(args.output,
            partial(complete_deepseek, api_key=config['api_key'], base_url=config['base_url']),
            ModelSettings(model=config['model'], temperature=.7, max_tokens=2048, timeout_seconds=60),
            task_pack=args.task_pack,
            **({'use_standing_human_feedback':True} if args.standing_human_feedback else {}),
            **({'task_ids':tuple(args.tasks)} if args.tasks else {}),
            **({'continue_after_length':True} if args.continue_after_length else {}))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
        print(f'Batch stopped; any saved evidence remains in {args.output}. '
              'Summary/playback require offline evidence validation before export.', file=sys.stderr)
        raise
    from experiments.robot_views import build_views
    build_views(args.output)
    print(json.dumps(dict(status=batch['status'], tasks=len(batch['tasks']), calls=len(batch['calls']))))
    if batch['status'] != 'completed':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
