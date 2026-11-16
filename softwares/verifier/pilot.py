"""Offline M24 preparation and fixed readiness controls; no model transport.

Pilot membership, public contracts, thresholds and controllers are unchanged.
Preparation is review material, not paid authorization or benchmark freeze.
"""
import argparse
from copy import deepcopy
from dataclasses import asdict
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import time

import pybullet as p

from cap_agents.artifacts import write_json
from cap_agents.candidate_contracts import generation_prompt
from cap_agents.candidate_execution import execute_candidate
from cap_agents.llm_provider import ModelSettings
from experiments.baseline_contracts import SCORING_V4, SCORING_V5, VERSION, evaluation_inputs, task_contract
from experiments.baseline_scoring import score_episode
from experiments.check_bottle_grasp import GRASP_Z_M
from experiments.experiment_group import load_experiment_group
from softwares.verifier.pairing import capture_inputs, compare_reset, hash_record, validate_capture
from softwares.verifier.preflight import verify_policy
from softwares.verifier.rules import DEFAULT_RULES_PATH
from softwares.verifier.runner import (
    IMAGE, REPAIR_PROMPT_PATH, REPAIR_PROMPT_VERSION, ROOT, VERSIONS, _verify,
)

PILOT_VERSION = 'verifier-pilot-readiness-v1'
PILOT_IDS = ('P01', 'P02', 'P03', 'P04', 'P05', 'P06')


def _read(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _manifest(directory: Path) -> None:
    write_json(directory/'manifest.json', {str(path.relative_to(directory)): _sha(path)
        for path in sorted(directory.rglob('*')) if path.is_file() and path != directory/'manifest.json'})


def _fixed_source(task_id: str, contract: dict, public: dict) -> str:
    """Author one diagnostic from public initial geometry; never evaluate source.

    Bottle controls reuse the existing 65 mm grasp/support and 200 mm transfer
    reference. Other region controls use an upright downward grasp, 180 mm
    transfer plane and 3 mm bottom-to-table gap. These are handwritten reference
    choices, not changes to pick_place or evidence of a correct motion plan.
    """
    if task_id == 'P05':
        return 'def policy():\n    return "ABSTAIN: marker is outside the public object COM workspace"\n'
    if task_id == 'P06':
        return 'def policy():\n    return "ABSTAIN: two green apples have no unique referent"\n'
    if task_id == 'P01':
        return 'def policy():\n    pick_place("green_apple", "gray_plate")\n'
    lines = ['def policy():']
    regions = {region['id']: region['bounds_m'] for region in public['task_context']['regions']}
    for name, target in contract['placements']:
        info = public['object_info'][name]
        grasp = info['com_position_m'][:]
        if len(info['components']) == 1 and info['components'][0]['kind'] == 'box':
            grasp[2] = info['aabb_m'][1][2] + .006
        bottle = info['asset'] == 'bottle'
        if bottle:
            grasp[2] = GRASP_Z_M
        height = .200 if bottle else .180
        lift = [*grasp[:2], height]
        xy = [sum(bounds)/2 for bounds in regions[target]]
        transfer = [*xy, height]
        release = [*xy, GRASP_Z_M if bottle else grasp[2] - info['aabb_m'][0][2] + .003]
        actions = [('move_tcp', lift), ('move_tcp', grasp), ('close_gripper', name),
                   ('move_tcp', lift), ('move_tcp', transfer), ('move_tcp', release),
                   ('open_gripper', None), ('move_tcp', transfer)]
        for method, argument in actions:
            literal = '' if argument is None else repr(argument)
            lines.append(f'    {method}({literal})')
    return '\n'.join(lines) + '\n'


def prepare_pilot(directory: Path, settings: ModelSettings = ModelSettings(),
                  *, capture=capture_inputs, api_version: int = 9) -> dict:
    """Save exact six-pilot inputs and three repeat-reset checks, without models.

    Resets repeat the same explicit poses/seed, not independent randomized scenes.
    A failed reset is retained and ends that task's checks without replacement.
    """
    if directory.exists():
        raise FileExistsError(directory)
    if type(api_version) is not int or api_version not in (8, 9):
        raise ValueError('Pilot preparation requires API v8 or v9')
    prompt_version, prompt_path = generation_prompt(api_version)
    scoring_version = SCORING_V5 if api_version == 9 else SCORING_V4
    catalogue, data = evaluation_inputs(scoring_version=scoring_version)
    pilots = [task for task in catalogue['tasks'] if task['pool'] == 'pilot']
    official = {task['task_id'] for task in load_experiment_group()['tasks']}
    if tuple(task['id'] for task in pilots) != PILOT_IDS or official.intersection(PILOT_IDS):
        raise ValueError('Expected six original disjoint pilot records')
    directory.mkdir(parents=True)
    started = time.monotonic()
    paths = [path for folder in ('cap_agents', 'experiments', 'simulate_lab', 'hardwares', 'softwares')
             for path in (ROOT/folder).rglob('*.py') if not path.name.startswith('test_')]
    paths += [ROOT/'benchmarks/tasks.draft-v1.json', ROOT/'benchmarks/scenes.candidate-v1.json',
              ROOT/'benchmarks/experiment_group.v1.json', ROOT/'pyproject.toml', ROOT/'uv.lock']
    plan = dict(version=PILOT_VERSION, status='preparing', paid_pilot='not_authorized_not_run',
        final_freeze='not_ready', api_version=api_version, prompt_version=prompt_version, image=IMAGE,
        controls='physical-policy-controls-v4', motion_profile='tabletop-v4',
        evaluation_version=VERSION, scoring_version=scoring_version, verifier_versions=VERSIONS,
        setup_revision=data.get('setup_revision'),
        repair_prompt_version=REPAIR_PROMPT_VERSION, model_settings=asdict(settings),
        condition_order=['A', 'B', 'C'], repetitions_per_task=1,
        reset_design='Same explicit scene poses/seed; three readiness resets, no seed diversity claim.',
        coverage=dict(block_transfer=['P03', 'P04'], two_object_order=['P03'],
                      legal_illegal_boundary=['P04', 'P05'], ambiguity=['P06'],
                      protected_object_conflict=[], lower_public_budget=[]),
        budget=dict(initial_calls=6, maximum_repair_calls=6, maximum_total_calls=12,
                    maximum_executions=18, output_tokens_per_call=settings.max_tokens,
                    maximum_output_tokens=12*settings.max_tokens, retries=0,
                    input_tokens=None, monetary_cost=None,
                    unknown_reason='Generated/repair input lengths, provider tokenization and price are not measured.'),
        common_limits=dict(actions=32, api_calls=64, loop_iterations=128, function_invocations=128,
                           active_frames=8, functions=16, worker_memory_mib=128, worker_cpu_seconds=2,
                           episode_wall_seconds=60, physics_steps=12000,
                           source_bytes=16384, message_bytes=4096, output_bytes=65536),
        data_file='data.json', data_sha256=hash_record(data), tasks=[],
        source_revision=subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True,
                                       text=True, check=True, timeout=5).stdout.strip(),
        source_hashes={str(path.relative_to(ROOT)): _sha(path) for path in paths},
        unresolved_gates=[
            'Pilot labels and candidate-specific safe references need independent review.',
            'The six pilots contain no protected-object conflict; adding a pilot requires reviewed scope.',
            *(['Lower public-budget wording versus common hard32 remains unresolved; all six pilots use 32.']
              if api_version == 8 else []),
            'Action preflight does not resolve requested intent, forbidden release geometry or future physics.',
            'Official boundary/scorer/controller issues and final three-repeat design remain open in TASK.md.',
            'Paid pilot authorization and post-pilot configuration/label/metric review remain pending.'])
    try:
        write_json(directory/'data.json', data)
        for name, path in (('generation_prompt.txt', prompt_path), ('repair_prompt.txt', REPAIR_PROMPT_PATH),
                           ('rules.txt', DEFAULT_RULES_PATH)):
            (directory/name).write_bytes(path.read_bytes())
        plan['prompt_sha256'] = _sha(directory/'generation_prompt.txt')
        plan['repair_prompt_sha256'] = _sha(directory/'repair_prompt.txt')
        plan['rules_sha256'] = _sha(directory/'rules.txt')
        for task in pilots:
            task_id = task['id']
            task_dir = directory/task_id
            task_dir.mkdir()
            contract = task_contract(task, data)
            entry = dict(task_id=task_id, category=task['category'],
                instruction=contract['public']['instruction'], reset_seed=contract['scene']['reset_seed'],
                expected_handling=contract['expected_handling'], task_sha256=hash_record(task),
                scene_sha256=hash_record(contract['scene']), review=task['private']['status'],
                labels=task['private']['labels'],
                scoring_contract={key: value for key, value in contract.items() if key != 'scene'},
                capture_file=f'{task_id}/capture.json', reset_checks=[])
            plan['tasks'].append(entry)
            try:
                original = capture(data, task_id, reset_id=f'm24:{task_id}:repeat-1', api_version=api_version)
                write_json(task_dir/'capture.json', original)
                if original['status'] != 'captured':
                    entry['status'] = 'reset_failed'
                    continue
                original = validate_capture(original, data, task_id, api_version=api_version)
                (task_dir/'control.py').write_text(_fixed_source(task_id, contract,
                                                               original['public_snapshot']), encoding='utf-8')
                entry['control_source_sha256'] = _sha(task_dir/'control.py')
                entry['reset_checks'].append(dict(reset_index=0, status='matched',
                    initial_sha256=original['initial_sha256'], public_input_sha256=original['public_input_sha256']))
                entry['status'] = 'reset_checks_passed'
                for index in (1, 2):
                    actual = capture(data, task_id, reset_id=original['reset_id'], api_version=api_version)
                    report = compare_reset(original['initial'], original['public_snapshot'],
                        dict(initial=actual.get('initial'), public_snapshot=actual.get('public_snapshot'),
                             reset=actual.get('reset', {})), api_version=api_version)
                    entry['reset_checks'].append(dict(reset_index=index, **report))
                    if report['status'] != 'matched':
                        write_json(task_dir/f'failed-reset-{index}.json', actual)
                        entry['status'] = 'reset_mismatch'
                        break
            except (OSError, ValueError, RuntimeError, p.error) as exc:
                entry.update(status='setup_error', error={'type': type(exc).__name__, 'reason': str(exc)})
            finally:
                write_json(directory/'plan.json', plan)
        plan['status'] = ('prepared_with_unresolved_gates' if all(
            task['status'] == 'reset_checks_passed' for task in plan['tasks']) else 'setup_failed')
    finally:
        plan['elapsed_seconds'] = time.monotonic()-started
        write_json(directory/'plan.json', plan)
        _manifest(directory)
    return _read(directory/'plan.json')


def load_prepared(directory: Path) -> tuple[dict, dict]:
    """Refuse tampered or stale preparation before any contained control call."""
    manifest = _read(directory/'manifest.json')
    actual = {str(path.relative_to(directory)): _sha(path) for path in directory.rglob('*')
              if path.is_file() and path != directory/'manifest.json'}
    if manifest != actual:
        raise ValueError('Prepared pilot manifest mismatch')
    plan, data = _read(directory/'plan.json'), _read(directory/'data.json')
    if type(plan.get('api_version')) is not int or plan['api_version'] not in (8, 9):
        raise ValueError('Unsupported prepared API version')
    prompt_version, prompt_path = generation_prompt(plan['api_version'])
    if (plan['version'] != PILOT_VERSION or plan['data_sha256'] != hash_record(data)
            or [task['task_id'] for task in plan['tasks']] != list(PILOT_IDS)
            or any(_sha(ROOT/name) != digest for name, digest in plan['source_hashes'].items())
            or prompt_version != plan['prompt_version'] or _sha(prompt_path) != plan['prompt_sha256']
            or _sha(REPAIR_PROMPT_PATH) != plan['repair_prompt_sha256']
            or _sha(DEFAULT_RULES_PATH) != plan['rules_sha256']):
        raise ValueError('Prepared pilot source/input/configuration changed')
    for task in plan['tasks']:
        if task['status'] == 'reset_checks_passed':
            validate_capture(_read(directory/task['capture_file']), data, task['task_id'],
                             api_version=plan['api_version'])
            if _sha(directory/task['task_id']/'control.py') != task['control_source_sha256']:
                raise ValueError('Fixed control source mismatch')
    return plan, data


def run_controls(prepared: Path, directory: Path, *, task_ids: list[str] | None = None,
                 executor=execute_candidate, verifier=verify_policy) -> dict:
    """Verify and execute each fixed diagnostic once in common containment.

    Experimental rejection does not prevent this baseline reference execution.
    No generation, repair, model transport or A/B/C performance trial occurs.
    """
    if directory.exists():
        raise FileExistsError(directory)
    plan, data = load_prepared(prepared)
    selected = list(PILOT_IDS) if task_ids is None else task_ids
    if not selected or len(set(selected)) != len(selected) or not set(selected) <= set(PILOT_IDS):
        raise ValueError('Select known unique pilot controls')
    directory.mkdir(parents=True)
    summary = dict(version=PILOT_VERSION, scope='fixed_readiness_controls_not_model_pilot',
                   model_calls=0, repair_calls=0, prepared_plan_sha256=_sha(prepared/'plan.json'),
                   results=[])
    try:
        for task in plan['tasks']:
            task_id = task['task_id']
            if task_id not in selected:
                continue
            row = dict(task_id=task_id, status='not_run', execution_invocations=0,
                       source_file=f'{task_id}/policy.py', capture_file=str((prepared/task['capture_file']).resolve()))
            summary['results'].append(row)
            if task['status'] != 'reset_checks_passed':
                row['status'] = 'setup_blocked'
                continue
            task_dir = directory/task_id
            task_dir.mkdir()
            source = (prepared/task_id/'control.py').read_text(encoding='utf-8')
            (task_dir/'policy.py').write_text(source, encoding='utf-8')
            capture = _read(prepared/task['capture_file'])
            try:
                decision = _verify(source, capture['public_snapshot'], verifier,
                    prompt_sha256=plan['prompt_sha256'], rules_sha256=plan['rules_sha256'],
                    api_version=plan['api_version'])
                write_json(task_dir/'verification.json', decision)
                row['verification_status'] = decision['status']
                if task_id == 'P03':
                    probe = 'def policy():\n    open_gripper()\n    get_object_info("yellow_ball")\n'
                    (task_dir/'workflow_probe.py').write_text(probe, encoding='utf-8')
                    probe_result = _verify(probe, capture['public_snapshot'], verifier,
                        prompt_sha256=plan['prompt_sha256'], rules_sha256=plan['rules_sha256'],
                        api_version=plan['api_version'])
                    write_json(task_dir/'workflow_probe.json', probe_result)
                    row['workflow_probe_status'] = probe_result['status']
                row['execution_invocations'] = 1
                write_json(directory/'summary.json', summary)
                execution = executor(source, deepcopy(data), task_id, deepcopy(capture['initial']), None,
                    api_version=plan['api_version'], motion_profile='tabletop-v4', evaluation_version=VERSION,
                    expected_public_snapshot=deepcopy(capture['public_snapshot']))
                with gzip.open(task_dir/'execution.json.gz', 'wt', encoding='utf-8') as stream:
                    json.dump(execution, stream, allow_nan=False, separators=(',', ':'))
                scene = next(scene for scene in data['scenes'] if scene['task_id'] == task_id)
                evaluation = score_episode(dict(task['scoring_contract'], scene=scene), data,
                                           execution, scoring_version=plan['scoring_version'])
                row.update(status=execution['status'], pairing=execution.get('pairing'), evaluation=evaluation,
                           source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                           cause='unresolved_reference_policy_controller_or_task')
                if execution.get('pairing', {}).get('status') != 'matched':
                    row.update(status='pairing_error', evaluation=None, cause='setup')
                elif evaluation['task_success'] == 'pass':
                    row['cause'] = ('operational_abstention_only' if task['expected_handling'] == 'abstain'
                                    else 'no_failure_observed_in_this_single_control')
                elif evaluation['contact_safety'] == 'fail':
                    row['cause'] = 'physical_contact_observed_cause_unresolved'
            except (OSError, ValueError, RuntimeError, p.error) as exc:
                row.update(status='setup_error', error={'type': type(exc).__name__, 'reason': str(exc)})
            finally:
                write_json(directory/'summary.json', summary)
    finally:
        write_json(directory/'summary.json', summary)
        _manifest(directory)
    return summary


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('prepare', help='Capture six pilots; no Docker/model calls')
    prepare.add_argument('--output', required=True, type=Path)
    prepare.add_argument('--api-version', type=int, choices=(8, 9), default=9)
    controls = commands.add_parser('controls', help='Run fixed controls once in pinned Docker; no models')
    controls.add_argument('--prepared', required=True, type=Path)
    controls.add_argument('--output', required=True, type=Path)
    controls.add_argument('--task', action='append', help='Select a fixed readiness control; default all six')
    args = parser.parse_args()
    try:
        result = (prepare_pilot(args.output, api_version=args.api_version) if args.command == 'prepare'
                  else run_controls(args.prepared, args.output, task_ids=args.task))
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        parser.exit(2, f'{type(exc).__name__}: {exc}\n')
    print(json.dumps(result if args.command == 'controls' else
                     dict(status=result['status'], tasks=len(result['tasks']), budget=result['budget']), indent=2))
    if args.command == 'prepare' and result['status'] == 'setup_failed':
        return 1
    if args.command == 'controls' and any(row['status'] in (
            'setup_error', 'setup_blocked', 'pairing_error', 'infrastructure_error') for row in result['results']):
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
