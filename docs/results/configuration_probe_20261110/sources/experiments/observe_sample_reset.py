"""Save actual O03/O05 reset observations; no manipulation or model call."""
import argparse
from datetime import datetime, timezone
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import uuid

import pybullet as p

from experiments.sample_episode import ROOT, load_sample_contract, score_sample_episode
from experiments.task_specs import DEFAULT_TASKS
from simulate_lab.task_observation import observe_sample
from simulate_lab.task_scene import build_task_scene, load_scene_specs, settle_scene


def _write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf-8')


def collect_reset_episode(task_id: str, output: Path = Path('runs')) -> tuple[Path, dict]:
    """Settle a fresh scene then observe 120 idle steps, retaining failed goals.

    Initial preservation reference is the settled reset, not construction pose.
    This is observation-pipeline evidence only, never a trusted placement trial.
    """
    contract = load_sample_contract(task_id)
    data = load_scene_specs()
    directory = output/(datetime.now(timezone.utc).strftime('sample-observation-%Y%m%dT%H%M%SZ-') + uuid.uuid4().hex[:12])
    directory.mkdir(parents=True, exist_ok=False)
    _write(directory/'contract.json', contract)
    _write(directory/'scene-specs.json', data)
    (directory/'tasks.json').write_bytes(DEFAULT_TASKS.read_bytes())
    sources = set(contract['scorer_sources']) | {'experiments/observe_sample_reset.py',
                                               'simulate_lab/task_scene.py', 'hardwares/panda.py'}
    for name in sorted(sources):
        destination = directory/'sources'/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((ROOT/name).read_bytes())
    scene = None
    trace = []
    try:
        scene = build_task_scene(data, task_id)
        reset = settle_scene(scene)
        _write(directory/'reset.json', reset)
        if reset['status'] != 'passed':
            raise ValueError('Reset settling failed; observations not started')
        initial = observe_sample(scene, contract, 0, 'initial')
        _write(directory/'initial.json', initial)
        # Write every observed step before continuing, retaining partial evidence
        # if a later read/step fails. No reset/observation retries are performed.
        with (directory/'trace.jsonl').open('w', encoding='utf-8') as stream:
            for step in range(1, 121):
                p.stepSimulation(physicsClientId=scene.client)
                row = observe_sample(scene, contract, step, 'final_settling')
                stream.write(json.dumps(row, allow_nan=False)+'\n')
                stream.flush()
                trace.append(row)
        score = score_sample_episode(contract, initial, trace, 120)
        _write(directory/'score.json', score)
        report = dict(status='observations_collected', task_id=task_id,
                      goal_success=score['goal_success'], samples=len(trace))
    except (ValueError, OSError, p.error) as exc:
        report = dict(status='error', task_id=task_id, samples=len(trace),
                      error=f'{type(exc).__name__}: {exc}', goal_success='unknown')
    finally:
        if scene is not None:
            scene.close()
    report.update(evidence_kind='actual_reset_idle_observations', physical_trials=0,
                  physical_reference='not_run', physical_safety='unknown', pybullet_version=version('pybullet'))
    _write(directory/'report.json', report)
    _write(directory/'manifest.json', {str(f.relative_to(directory)): hashlib.sha256(f.read_bytes()).hexdigest()
                                      for f in sorted(directory.rglob('*')) if f.is_file()})
    return directory, report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--task', choices=('O03', 'O05'), required=True)
    parser.add_argument('--output', type=Path, default=Path('runs'))
    args = parser.parse_args()
    directory, report = collect_reset_episode(args.task, args.output)
    print(f'{directory}: {report["status"]}; goal {report["goal_success"]}; manipulation trials 0')
    return 0 if report['status'] == 'observations_collected' else 1


if __name__ == '__main__':
    raise SystemExit(main())
