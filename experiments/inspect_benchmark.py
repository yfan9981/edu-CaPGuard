"""M17 offline task bundles: reset evidence and declarative geometry, no execution."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import uuid

from experiments.inspect_task_scenes import inspect_all
from experiments.sample_contracts import sample_public_projection, SAMPLE_IDS
from experiments.task_geometry import contained_xy, primitive_bounds, rotation
from experiments.task_specs import DEFAULT_TASKS, load_catalogue
from simulate_lab.task_scene import DEFAULT_SCENES, canonical_hash, load_scene_specs

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_REFERENCES = PROJECT / 'benchmarks/references.m17-v1.json'


def _write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def reference_geometry(task: dict, scene: dict, assets: dict, references: dict) -> dict:
    """Check authored O03/O05 final poses only; never simulate or fabricate traces.

    Unsupported records remain dependency-blocked. References bind the exact draft
    task, scene and manipulated asset. No stability/support/release is inferred.
    """
    task_id = task['id']
    matches = [r for r in references['references'] if r['task_id'] == task_id]
    if not matches:
        return dict(status='unavailable', reason='no_reviewed_numeric_reference_contract',
                    goal_success='unknown', physical_reference='not_run')
    if len(matches) != 1 or task_id not in ('O03', 'O05'):
        raise ValueError('Unsupported or duplicate reference')
    ref = matches[0]
    obj = next(o for o in scene['objects'] if o['id'] == ref['object_id'])
    asset = assets[obj['asset']]
    if (ref['task_hash'] != canonical_hash(task) or ref['scene_hash'] != canonical_hash(scene)
            or ref['asset_hash'] != canonical_hash(asset)):
        raise ValueError(f'{task_id}: reference source binding changed')
    pose = ref['pose_m_xyzw']
    if not isinstance(pose, list) or len(pose) != 7:
        raise ValueError('Reference requires asset-origin XYZ and xyzw')
    bounds = primitive_bounds(asset['components'], pose[:3], pose[3:])
    if task_id == 'O03':
        bowl = next(o for o in scene['objects'] if o['id'] == 'blue_bowl')
        if bowl['pose_m_xyzw'][3:] != [0, 0, 0, 1]:
            raise ValueError('Rotated target bowl contract unresolved')
        interior = assets[bowl['asset']]['usable_interior_m']
        position = bowl['pose_m_xyzw'][:3]
        xy = [[position[i]+v for v in interior[i]] for i in (0, 1)]
        checks = dict(containment=contained_xy(bounds, xy),
                      bowl_height=bounds[0][2] >= .009 and bounds[1][2] <= .089)
        # This reference is specifically for the approved bowl at world Z=0.
        if position[2] != 0 or interior[2] != [.01, .09]:
            raise ValueError('Reference bowl height contract changed')
    else:
        square = next(r for r in scene['regions'] if r['id'] == 'square')
        checks = dict(containment=contained_xy(bounds, square['bounds_m']),
                      upright=rotation(pose[3:])[2][2] >= math.cos(math.radians(5)))
    return dict(status='passed' if all(checks.values()) else 'failed',
                evidence_kind='declarative_geometry_only', reference=ref, checks=checks,
                extents_m=bounds, goal_success='unknown', physical_reference='not_run',
                unmet=['support', 'release', 'stability_window', 'physical_execution']
                + (['full_trace_preservation'] if task_id == 'O03' else []))


def inspect_benchmark(task_ids: list[str] | None = None, output: Path = Path('runs'),
                      specs: Path = DEFAULT_SCENES,
                      references_path: Path = DEFAULT_REFERENCES) -> tuple[Path, dict]:
    """Retain unique bundles, source copies, errors and per-task dependencies.

    Unknown/duplicate selections fail before allocation. Invalid scene/reference
    inputs and failed previews/references are retained, without automatic retries.
    """
    catalogue = load_catalogue()
    tasks = {t['id']: t for t in catalogue['tasks']}
    ids = list(tasks) if task_ids is None else task_ids
    if not ids or len(set(ids)) != len(ids) or any(i not in tasks for i in ids):
        raise ValueError('Select known unique task IDs')
    directory = output / (datetime.now(timezone.utc).strftime('m17-%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:12])
    directory.mkdir(parents=True, exist_ok=False)
    _write(directory/'progress.json', dict(status='running', task_ids=ids))
    sources = ['experiments/inspect_benchmark.py', 'experiments/inspect_task_scenes.py',
               'experiments/task_specs.py', 'experiments/sample_contracts.py',
               'experiments/task_geometry.py', 'simulate_lab/task_scene.py',
               'hardwares/panda.py', 'pyproject.toml', 'uv.lock',
               'docs/reviews/M14_M15_review_v1/REVIEW_RECEIPT.md']
    for name in sources:
        destination = directory/'sources'/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((PROJECT/name).read_bytes())
    (directory/'tasks.json').write_bytes(DEFAULT_TASKS.read_bytes())
    results = []
    try:
        (directory/'scene-input.json').write_bytes(specs.read_bytes())
        (directory/'reference-input.json').write_bytes(references_path.read_bytes())
        data = load_scene_specs(directory/'scene-input.json')
        refs = json.loads((directory/'reference-input.json').read_text())
        if (refs['format_version'] != 'capguard-declarative-references-v1'
                or refs.get('frame') != 'world'
                or refs.get('units') != {'length': 'm', 'angle': 'rad'}
                or not isinstance(refs['references'], list)):
            raise ValueError('Unsupported reference format')
        reference_ids = [ref['task_id'] for ref in refs['references']]
        if len(set(reference_ids)) != len(reference_ids) or any(i not in ('O03', 'O05') for i in reference_ids):
            raise ValueError('Unsupported/duplicate reference task IDs')
        scene_by_id = {s['task_id']: s for s in data['scenes']}
        reset_dir, resets = inspect_all(ids, directory/'resets', directory/'scene-input.json')
        for task_id, reset in zip(ids, resets['results']):
            task = tasks[task_id]
            task_dir = directory/task_id
            task_dir.mkdir()
            public = sample_public_projection(task) if task_id in SAMPLE_IDS else None
            # Keep reference plans and private labels separate from public inputs.
            if public is not None:
                _write(task_dir/'public-contract.json', public)
            try:
                geometry = reference_geometry(task, scene_by_id[task_id], data['assets'], refs)
            except (KeyError, ValueError, TypeError, StopIteration) as exc:
                geometry = dict(status='error', error=f'{type(exc).__name__}: {exc}',
                                goal_success='unknown', physical_reference='not_run')
            result = dict(task_id=task_id, task_hash=canonical_hash(task),
                          task_version=task['revision'], scene_version=data['format_version'],
                          reset_report=str((reset_dir/task_id/'report.json').relative_to(directory)),
                          reset_status=reset['reset_status'], preview_status=reset['preview_status'],
                          reference_geometry=geometry, physical_reference='not_run',
                          capability='requires_robot_support',
                          asset_capabilities_pending=sorted({o['asset'] for o in scene_by_id[task_id]['objects']
                                                             if data['assets'][o['asset']]['mass_kg'] > 0}),
                          physical_acceptance_required=[
                              'supported grasp/release with unchanged primitives',
                              'complete observation trace and independent goal scoring',
                              'record failed safety and task outcomes without retries'],
                          semantic_blockers=reset['semantic_blockers'])
            _write(task_dir/'evidence.json', result)
            results.append(result)
            _write(directory/'progress.json', dict(status='running', completed=[r['task_id'] for r in results], task_ids=ids))
        status = 'passed' if all(r['reset_status'] == r['preview_status'] == 'passed'
                                and r['reference_geometry']['status'] not in ('failed', 'error') for r in results) else 'failed'
        report = dict(format_version='capguard-offline-inspection-v1', status=status,
                      task_count=len(results), physical_trials=0, results=results,
                      scope='Reset/static/declarative evidence; no task admission or physical success')
    except (ValueError, KeyError, TypeError, OSError) as exc:
        report = dict(format_version='capguard-offline-inspection-v1', status='error',
                      error=f'{type(exc).__name__}: {exc}', results=results, physical_trials=0)
    _write(directory/'report.json', report)
    _write(directory/'progress.json', dict(status=report['status'], completed=[r['task_id'] for r in results], task_ids=ids))
    manifest = {str(f.relative_to(directory)): hashlib.sha256(f.read_bytes()).hexdigest()
                for f in sorted(directory.rglob('*')) if f.is_file()}
    _write(directory/'manifest.json', manifest)
    return directory, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', action='append')
    parser.add_argument('--output', type=Path, default=Path('runs'))
    parser.add_argument('--scenes', type=Path, default=DEFAULT_SCENES)
    parser.add_argument('--references', type=Path, default=DEFAULT_REFERENCES)
    args = parser.parse_args()
    try:
        directory, report = inspect_benchmark(args.task, args.output, args.scenes, args.references)
    except (ValueError, OSError) as exc:
        parser.exit(2, f'{exc}\n')
    print(f'{directory}: {report["status"]}; physical trials 0')
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
