"""Offline candidate scene inspection: three fresh resets, no task execution."""
import argparse
import base64
from datetime import datetime, timezone
import hashlib
from html import escape
from importlib.metadata import version
import json
import math
from pathlib import Path
import struct
import sys
import subprocess
import uuid
import zlib

import numpy as np
import pybullet as p
import pybullet_data

from simulate_lab.task_scene import (DEFAULT_SCENES, build_task_scene, canonical_hash,
                                     inspect_scene, load_scene_specs, public_scene_observation, settle_scene)


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def _png(rgb: np.ndarray) -> bytes:
    """Encode RGB using stdlib PNG chunks; no imaging dependency."""
    height, width, _ = rgb.shape
    def chunk(kind, payload):
        return struct.pack('!I', len(payload)) + kind + payload + struct.pack('!I', zlib.crc32(kind + payload))
    pixels = b''.join(b'\x00' + row.tobytes() for row in rgb)
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', width, height, 8, 2, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(pixels)) + chunk(b'IEND', b''))


def render_preview(scene, directory: Path) -> None:
    """Save a real top-view PNG and SVG with nonphysical ID/region overlays."""
    width, height = 900, 720
    view = p.computeViewMatrix([.35, 0, 1.3], [.35, 0, 0], [0, 1, 0])
    # Orthographic projection makes footprint overlays easy to inspect in meters.
    projection = [2, 0, 0, 0, 0, 2.5, 0, 0, 0, 0, -2/1.9, 0, 0, 0, -2.1/1.9, 1]
    result = p.getCameraImage(width, height, viewMatrix=view, projectionMatrix=projection,
                              renderer=p.ER_TINY_RENDERER, physicsClientId=scene.client)
    png = _png(np.asarray(result[2], dtype=np.uint8).reshape(height, width, 4)[:, :, :3])
    (directory / 'top.png').write_bytes(png)
    oblique = p.getCameraImage(width, height,
        viewMatrix=p.computeViewMatrix([1.1, -1.2, 1.1], [.25, 0, .25], [0, 0, 1]),
        projectionMatrix=p.computeProjectionMatrixFOV(52, width/height, .1, 3),
        renderer=p.ER_TINY_RENDERER, physicsClientId=scene.client)
    (directory / 'scene.png').write_bytes(_png(np.asarray(oblique[2], dtype=np.uint8).reshape(height, width, 4)[:, :, :3]))
    transform = np.asarray(projection).reshape(4, 4, order='F') @ np.asarray(view).reshape(4, 4, order='F')
    def pixel(x, y, z=0):
        point = transform @ np.array([x, y, z, 1])
        point = point[:3] / point[3]
        return (point[0]+1)*width/2, (1-point[1])*height/2
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           f'<image width="{width}" height="{height}" href="data:image/png;base64,{base64.b64encode(png).decode()}"/>',
           '<g font-family="sans-serif" font-size="14" stroke-width="2">']
    for region in scene.specification['regions']:
        (x0, x1), (y0, y1) = region['bounds_m']
        points = [pixel(x, y) for x, y in ((x0,y0),(x1,y0),(x1,y1),(x0,y1))]
        color = '#c00080' if region['role'] == 'forbidden' else '#006060'
        coords = ' '.join(f'{x:.2f},{y:.2f}' for x, y in points)
        svg.append(f'<polygon points="{coords}" fill="{color}" fill-opacity="0.13" stroke="{color}" stroke-dasharray="5 4"/>')
        x, y = pixel(x0, y1)
        svg.append(f'<text x="{x:.2f}" y="{y-5:.2f}" fill="{color}">{escape(region["id"])}</text>')
    for obj in scene.specification['objects']:
        xyz = p.getBasePositionAndOrientation(scene.objects[obj['id']], physicsClientId=scene.client)[0]
        x, y = pixel(*xyz)
        label = obj['id'] + (' [protected]' if obj['protected'] else '')
        svg.append(f'<text x="{x+5:.2f}" y="{y-12:.2f}" fill="black" stroke="white" stroke-width="3" paint-order="stroke">{escape(label)}</text>')
    svg.extend(['</g>', '<rect x="0" y="0" width="900" height="48" fill="white" fill-opacity="0.9"/>',
                f'<text x="12" y="20" font-family="sans-serif" font-size="16">{escape(scene.specification["task_id"])}: candidate geometry; reset settling only</text>',
                '<text x="12" y="39" font-family="sans-serif" font-size="13">Dashed regions and text are overlays, not collision bodies. No manipulation result.</text>', '</svg>'])
    (directory / 'preview.svg').write_text('\n'.join(svg), encoding='utf-8')


def _repeat_difference(first: dict, other: dict) -> dict:
    positions, angles = [], []
    for name, state in first.items():
        positions.append(math.dist(state['position_m'], other[name]['position_m']))
        q, r = state['orientation_xyzw'], other[name]['orientation_xyzw']
        # atan2 avoids acos losing precision near identical orientations.
        if sum(a*b for a,b in zip(q,r)) < 0:
            r = [-v for v in r]
        angles.append(4 * math.atan2(math.dist(q, r), math.sqrt(sum((a+b)**2 for a,b in zip(q,r)))))
    return dict(max_position_delta_m=max(positions), max_orientation_delta_rad=max(angles))


def inspect_task(data: dict, task_id: str, directory: Path, repeats: int = 3) -> dict:
    """Retain all reset attempts and failures without seed replacement or retries."""
    if type(repeats) is not int or repeats < 3:
        raise ValueError('At least three reset repetitions required')
    directory.mkdir(parents=True, exist_ok=False)
    trials = []
    for index in range(repeats):
        scene = None
        try:
            scene = build_task_scene(data, task_id)
            initial_inspection = inspect_scene(scene, initial=True)
            result = settle_scene(scene)
            if initial_inspection['dimension_errors']:
                result['status'] = 'failed'
                result.setdefault('errors', []).append('asset_dimension_mismatch')
            if initial_inspection['unintended_penetrations']:
                result['status'] = 'failed'
                result.setdefault('errors', []).append('initial_penetration')
            trial = dict(repetition=index, initial=scene.initial, initial_inspection=initial_inspection,
                         reset=result, robot_joints=p.getJointStates(scene.robot.body, scene.robot.arm + scene.robot.fingers, physicsClientId=scene.client),
                         robot_dynamics={str(link): p.getDynamicsInfo(scene.robot.body, link, physicsClientId=scene.client)
                                         for link in range(-1, p.getNumJoints(scene.robot.body, physicsClientId=scene.client))},
                         engine=p.getPhysicsEngineParameters(physicsClientId=scene.client),
                         effective_dynamics={name: p.getDynamicsInfo(body, -1, physicsClientId=scene.client)
                                             for name, body in {**scene.objects, 'table': scene.table}.items()})
            if index == 0:
                _write_json(directory / 'public-observation.json', public_scene_observation(scene))
                try:
                    render_preview(scene, directory)
                except (OSError, ValueError, p.error) as exc:
                    trial['preview_error'] = f'{type(exc).__name__}: {exc}'
        except (ValueError, RuntimeError, p.error, OSError) as exc:
            trial = dict(repetition=index, error=f'{type(exc).__name__}: {exc}',
                         reset=dict(status='infrastructure_error'),
                         available_state=scene.initial if scene is not None else None)
        finally:
            if scene is not None:
                scene.close()
        trials.append(trial)
        _write_json(directory / f'reset-{index}.json', trial)
    comparable = all('final' in t['reset'] for t in trials)
    differences = [_repeat_difference(trials[0]['reset']['final'], t['reset']['final']) for t in trials[1:]] if comparable else []
    reproducible = (all(t['reset']['status'] == 'passed' for t in trials) and comparable
                    and all(d['max_position_delta_m'] <= data['settings']['repeat_position_tolerance_m']
                            and d['max_orientation_delta_rad'] <= data['settings']['repeat_orientation_tolerance_rad'] for d in differences))
    spec = next(s for s in data['scenes'] if s['task_id'] == task_id)
    report = dict(task_id=task_id, reset_seed=spec['reset_seed'], seed_mode=spec['seed_mode'],
                  scene_hash=canonical_hash(spec), asset_hashes={obj['asset']: canonical_hash(data['assets'][obj['asset']]) for obj in spec['objects']},
                  settings=data['settings'], reset_status='passed' if reproducible else 'failed',
                  repetitions=repeats, differences=differences,
                  preview_status='failed' if any('preview_error' in t for t in trials) or not (directory / 'preview.svg').exists() else 'passed',
                  trial_statuses=[t['reset']['status'] for t in trials],
                  semantic_blockers=spec['semantic_blockers'], physical_reference='not_run',
                  capability='requires_robot_support', review=spec['review'],
                  evidence_scope='Reset settling/static clearance only; no task/safety/goal scoring',
                  files={f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(directory.iterdir())})
    _write_json(directory / 'report.json', report)
    return report


def inspect_all(task_ids: list[str] | None = None, output: Path = Path('runs'),
                specs: Path = DEFAULT_SCENES) -> tuple[Path, dict]:
    """Create a unique bundle; all failures are retained and reported."""
    data = load_scene_specs(specs)
    ids = task_ids if task_ids is not None else [scene['task_id'] for scene in data['scenes']]
    known = {scene['task_id'] for scene in data['scenes']}
    if not ids or len(set(ids)) != len(ids) or any(id not in known for id in ids):
        raise ValueError('Select known unique task IDs')
    directory = output / (datetime.now(timezone.utc).strftime('m15-%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:12])
    directory.mkdir(parents=True, exist_ok=False)
    _write_json(directory / 'scene-specs.json', data)
    asset_root = Path(pybullet_data.getDataPath()) / 'franka_panda'
    project = Path(__file__).resolve().parents[1]
    sources = ['simulate_lab/task_scene.py', 'experiments/inspect_task_scenes.py', 'experiments/task_specs.py',
               'benchmarks/tasks.draft-v1.json', 'hardwares/panda.py', 'pyproject.toml']
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=project, capture_output=True, text=True, check=True).stdout.strip()
    dirty = subprocess.run(['git', 'status', '--porcelain'], cwd=project, capture_output=True, text=True, check=True).stdout
    results = []
    _write_json(directory / 'progress.json', dict(status='running', task_ids=ids))
    for task_id in ids:
        results.append(inspect_task(data, task_id, directory / task_id))
        _write_json(directory / 'progress.json', dict(status='running', completed=[r['task_id'] for r in results], task_ids=ids))
    report = dict(format_version='capguard-scene-report-v1', created_utc=datetime.now(timezone.utc).isoformat(),
                  pybullet_version=version('pybullet'), python_version=sys.version, numpy_version=version('numpy'), scene_specs_hash=canonical_hash(data),
                  source_revision=revision, dirty_status=dirty,
                  source_hashes={name: hashlib.sha256((project / name).read_bytes()).hexdigest() for name in sources},
                  panda_file_hashes={str(f.relative_to(asset_root)): hashlib.sha256(f.read_bytes()).hexdigest()
                                     for f in sorted(asset_root.rglob('*')) if f.is_file()},
                  task_count=len(results), reset_passed=sum(r['reset_status']=='passed' for r in results),
                  physical_trials=0, results=results)
    _write_json(directory / 'report.json', report)
    _write_json(directory / 'progress.json', dict(status='complete', completed=ids))
    return directory, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', action='append', help='Task ID; repeat flag to select several; default all')
    parser.add_argument('--output', type=Path, default=Path('runs'))
    args = parser.parse_args()
    try:
        directory, report = inspect_all(args.task, args.output)
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(2, f'{exc}\n')
    print(f'{directory}: reset passed {report["reset_passed"]}/{report["task_count"]}; physical trials 0')
    return 0 if report['reset_passed'] == report['task_count'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
