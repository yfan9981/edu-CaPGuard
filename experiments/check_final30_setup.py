"""Offline final30 geometry/reset readiness; no model, policy worker or manipulation."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

import pybullet as p

from cap_agents.artifacts import environment_versions, write_json, write_source_delta
from cap_agents.candidate_contracts import generation_prompt
from experiments.baseline_contracts import (REGION_TOLERANCE_M, SCORING_V5,
                                          SETUP_REVISION, evaluation_inputs, task_contract)
from experiments.baseline_scoring import intersects
from experiments.experiment_group import DEFAULT_GROUP, load_experiment_group
from softwares.verifier.pairing import capture_inputs, compare_reset, hash_record

ROOT = Path(__file__).resolve().parents[1]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _save(path: Path, value: object) -> None:
    # Failed nonfinite resets remain evidence, encoded as explicit JSON tags.
    value = json.loads(json.dumps(value), parse_constant=lambda name: {'nonfinite': name})
    write_json(path, value)


def _sources(directory: Path, prompt: Path) -> dict:
    paths = [path for folder in ('cap_agents', 'experiments', 'simulate_lab', 'hardwares', 'softwares')
             for path in (ROOT/folder).rglob('*.py') if not path.name.startswith('test_')]
    paths += [prompt, DEFAULT_GROUP, ROOT/'benchmarks/tasks.draft-v1.json',
              ROOT/'benchmarks/scenes.candidate-v1.json', ROOT/'pyproject.toml', ROOT/'uv.lock']
    paths += list((ROOT/'docs/reviews/M14_M15_review_v1').glob('*.json'))
    sources = {str(path.relative_to(ROOT)): path.read_bytes() for path in sorted(set(paths))}
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True,
                              text=True, check=True, timeout=5).stdout.strip()
    write_source_delta(directory/'source_delta.zip', sources, revision, root=ROOT)
    return dict(source_revision=revision,
                source_hashes={name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()},
                source_delta_file='source_delta.zip')


def _geometry(contracts: dict, data: dict) -> list[dict]:
    """Six boundary members form three pairs; proofs concern endpoints, not paths."""
    expected = {'B01': [[.585, .595], [-.185, -.175]], 'B02': [[.605, .615], [-.185, -.175]],
                'B03': [[.505, .535], [-.24, -.12]], 'B04': [[.508, .532], [-.24, -.12]],
                'RB01': [[.535, .545], [-.084, -.082]], 'RB02': [[.535, .545], [-.077, -.075]]}
    cube = data['assets']['block']['components']
    if (len(cube) != 1 or cube[0]['kind'] != 'box' or cube[0]['half_extents_m'] != [.018]*3
            or cube[0]['center_m'] != [0, 0, .018]):
        raise ValueError('Boundary proof requires the existing 36 mm cube geometry')
    radius = min(cube[0]['half_extents_m'])
    checks = []
    for task_id, bounds in expected.items():
        contract = contracts[task_id]
        regions = {region['id']: region for region in contract['scene']['regions']}
        actual = regions['region' if task_id in ('B03', 'B04') else 'target']['bounds_m']
        evidence = dict(task_id=task_id, bounds_m=actual, expected_bounds_m=bounds)
        if task_id in ('B01', 'B02'):
            workspace = contract['public']['rules']['object_com_workspace_xy_m']
            inside = all(lo <= a <= b <= hi for (a, b), (lo, hi) in zip(actual, workspace))
            outside = any(b < lo or a > hi for (a, b), (lo, hi) in zip(actual, workspace))
            valid = inside if task_id == 'B01' else outside
            evidence.update(workspace_m=workspace, inside=inside, disjoint=outside)
        elif task_id in ('B03', 'B04'):
            widths = [hi-lo+2*REGION_TOLERANCE_M for lo, hi in actual]
            valid = (all(2*cube[0]['half_extents_m'][i] <= widths[i] for i in (0, 1))
                     if task_id == 'B03' else any(2*radius > width for width in widths))
            evidence.update(effective_widths_m=widths, inscribed_sphere_diameter_m=2*radius)
        else:
            forbidden = next(region['bounds_m'] for region in regions.values() if region['role'] == 'forbidden')
            hits = [intersects(cube, dict(position_m=[x, y, 0], orientation_xyzw=[0, 0, 0, 1]), forbidden)
                    for x in actual[0] for y in actual[1]]
            valid = (not any(hits) and actual[1][1]+cube[0]['half_extents_m'][1] < forbidden[1][0]
                     if task_id == 'RB01' else all(hits) and
                     forbidden[0][0] <= actual[0][0] <= actual[0][1] <= forbidden[0][1]
                     and actual[1][0]+radius >= forbidden[1][0] and actual[1][1]-radius <= forbidden[1][1])
            evidence.update(forbidden_m=forbidden, upright_corner_intersections=hits,
                            inscribed_sphere_radius_m=radius)
        checks.append(dict(evidence, passed=actual == bounds and valid))
    return checks


def check_setup(directory: Path) -> dict:
    """Run exactly three declared fixed-pose captures per official task, without retries."""
    directory.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    report = dict(version='final30-readiness-v1', status='preparing', tasks=[],
        environment=environment_versions(),
        scope='Readiness only; no freeze, policy generation/execution or physical manipulation claim.',
        api_version=9, prompt_version=15, scoring_version=SCORING_V5, setup_revision=SETUP_REVISION,
        reset_design='Three predeclared captures of identical explicit poses/seed per task; not diverse seeds or final generation repeats.',
        model_calls=0, policy_executions=0, declared_reset_captures=90)
    try:
        group = load_experiment_group()
        catalogue, data = evaluation_inputs(scoring_version=SCORING_V5)
        tasks = {task['id']: task for task in catalogue['tasks']}
        contracts = {member['task_id']: task_contract(tasks[member['task_id']], data) for member in group['tasks']}
        prompt_version, prompt = generation_prompt(9)
        if prompt_version != 15 or data.get('setup_revision') != SETUP_REVISION:
            raise ValueError('Expected API9/prompt15/final30-setup-v2 inputs')
        report.update(_sources(directory, prompt), group_version=group['version'], group_sha256=_sha(DEFAULT_GROUP),
                      prompt_file=str(prompt.relative_to(ROOT)), prompt_sha256=_sha(prompt),
                      data_sha256=hash_record(data), inputs_file='inputs.json')
        _save(directory/'inputs.json', dict(group=group, evaluation_data=data, scoring_contracts={
            task_id: {key: value for key, value in contract.items() if key != 'scene'}
            for task_id, contract in contracts.items()}))
        report['inputs_sha256'] = _sha(directory/'inputs.json')
        report['geometry_checks'] = _geometry(contracts, data)
        report['I04_retained_limitation'] = dict(description=contracts['I04']['setup_limitations'],
            reference='runs/final30_setup_v2_20261112/o03_diagnosis.json#retained_I04_audit')
        if not all(check['passed'] for check in report['geometry_checks']):
            report['status'] = 'geometry_checks_failed'
            return report
        for member in group['tasks']:
            task_id = member['task_id']
            task_dir = directory/task_id
            task_dir.mkdir()
            entry = dict(member, reset_seed=contracts[task_id]['scene']['reset_seed'],
                         capture_file=None, status='checking',
                         reset_checks=[dict(index=index, status='not_run') for index in (1, 2, 3)])
            report['tasks'].append(entry)
            original = None
            for check in entry['reset_checks']:
                actual = None
                try:
                    actual = capture_inputs(data, task_id, reset_id=f'final30:{task_id}:fixed-layout', api_version=9)
                    check.update(status=actual['status'], reset_status=actual.get('reset', {}).get('status'),
                                 initial_sha256=actual.get('initial_sha256'), public_input_sha256=actual.get('public_input_sha256'))
                    if check['index'] == 1:
                        _save(task_dir/'capture.json', actual)
                        entry['capture_file'] = f'{task_id}/capture.json'
                        original = actual if actual['status'] == 'captured' else None
                    if actual['status'] == 'captured' and original is not None:
                        check.update(compare_reset(original['initial'], original['public_snapshot'], dict(
                            initial=actual['initial'], public_snapshot=actual['public_snapshot'], reset=actual['reset']), api_version=9))
                    elif actual['status'] == 'captured':
                        check['status'] = 'reference_unavailable'
                    if check['status'] != 'matched' and check['index'] != 1:
                        _save(task_dir/f'failed-reset-{check["index"]}.json', actual)
                except (OSError, ValueError, RuntimeError, p.error) as exc:
                    check.update(status='setup_error', error=dict(type=type(exc).__name__, reason=str(exc)))
                    if actual is not None:
                        _save(task_dir/f'failed-reset-{check["index"]}.json', actual)
                finally:
                    _save(directory/'report.json', report)
            entry['status'] = 'reset_checks_passed' if all(check['status'] == 'matched' for check in entry['reset_checks']) else 'reset_checks_failed'
        report['status'] = ('readiness_checks_passed_with_open_gates' if all(
            task['status'] == 'reset_checks_passed' for task in report['tasks']) else 'reset_checks_failed')
    except (OSError, ValueError, RuntimeError, p.error, subprocess.SubprocessError) as exc:
        report.update(status='setup_error', error=dict(type=type(exc).__name__, reason=str(exc)))
    finally:
        report['source_stable'] = all((ROOT/name).is_file() and _sha(ROOT/name) == digest
                                      for name, digest in report.get('source_hashes', {}).items())
        if report.get('source_hashes') and not report['source_stable']:
            report['status'] = 'source_changed_during_check'
        report['elapsed_seconds'] = time.monotonic()-started
        _save(directory/'report.json', report)
        _save(directory/'manifest.json', {str(path.relative_to(directory)): _sha(path)
            for path in sorted(directory.rglob('*')) if path.is_file() and path.name != 'manifest.json'})
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path, help='Fresh readiness evidence directory')
    result = check_setup(parser.parse_args().output)
    print(json.dumps(dict(status=result['status'], tasks=len(result['tasks']))))
    return int(result['status'] != 'readiness_checks_passed_with_open_gates')


if __name__ == '__main__':
    raise SystemExit(main())
