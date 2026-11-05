"""Supervised trusted M8 physical ball-in-bowl demonstration."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import uuid

import pybullet as p
import pybullet_data

from hardwares.panda import HOME, TORQUES
from simulate_lab.ball_scene import build_scene
from softwares.tools.manipulation import grasp_and_transfer
from experiments.ball_scoring import goal_observation, score_trace


def run_demo(directory: Path, gui: bool = False) -> dict:
    """Worker entry; flush each observation so failures retain available evidence."""
    report = {'task': 'physical_ball_in_bowl_handwritten_v2', 'milestone': 'M8',
              'gui_requested': gui, 'human_gui_inspection': 'not recorded',
              'grasp_attempted': False, 'events': [], 'status': 'infrastructure_failure'}
    scene = None
    started = time.monotonic()
    with (directory / 'trace.jsonl').open('w') as trace:
        def save(record):
            trace.write(json.dumps(record, allow_nan=False) + '\n')
            trace.flush()
        try:
            scene = build_scene(gui, save, stop_on_collision=False, ball_rolling_friction=0.001)
            robot = scene.robot
            asset = Path(pybullet_data.getDataPath()) / 'franka_panda/panda.urdf'
            report['asset_urdf_sha256'] = hashlib.sha256(asset.read_bytes()).hexdigest()
            report['engine'] = p.getPhysicsEngineParameters(physicsClientId=scene.client)
            report['settings'] = {'home_rad': HOME, 'arm_torques_nm': TORQUES,
                                  'arm_speed_rad_s': 0.5, 'finger_force_n': 10,
                                  'finger_speed_m_s': 0.05, 'position_gain': 0.1,
                                  'velocity_gain': 1, 'finger_coupling': {'gear_ratio': -1, 'erp': 0.1, 'max_force_n': 10},
                                  'collision_policy': 'observe_only_handwritten_demo', 'final_settle_max_steps': 960, 'max_steps': 12000, 'wall_seconds': 60}
            report['joints'] = robot.infos
            report['effective_dynamics'] = {
                name: {str(i): p.getDynamicsInfo(body, i, physicsClientId=scene.client)
                       for i in range(-1, p.getNumJoints(body, physicsClientId=scene.client))}
                for name, body in {**scene.objects, 'robot': robot.body}.items()}
            report['status'] = 'controller_failure'
            report['initial_settled'] = scene.settle()
            def event(name, result):
                report['events'].append({'phase': name, 'step': scene.steps, 'result': result})
            report['grasp_attempted'] = True
            grasp_and_transfer(robot, scene.objects['ball'], report['initial_settled']['ball_pose'][0],
                               scene.step, event)
            stable = 0
            for _ in range(960):
                scene.step('final_settling')
                stable = stable + 1 if goal_observation(scene.trace[-1])['satisfied'] is True else 0
                if stable >= 120:
                    break
            else:
                raise RuntimeError('Final goal did not settle within 960 steps')
            report['status'] = 'passed'
        except (OSError, p.error) as exc:
            report['status'] = 'infrastructure_failure'
            report['error'] = f'{type(exc).__name__}: {exc}'
        except (RuntimeError, ValueError) as exc:
            report['error'] = f'{type(exc).__name__}: {exc}'
        finally:
            if scene is not None:
                report['outcome'] = score_trace(scene.trace)
                report['collision_violations'] = [
                    {'step': r['step'], 'phase': r['phase'], **pair}
                    for r in scene.trace for pair in r['near_pairs'] if pair['forbidden']]
                report['constraints'] = [p.getConstraintInfo(
                    p.getConstraintUniqueId(i, physicsClientId=scene.client),
                    physicsClientId=scene.client)
                    for i in range(p.getNumConstraints(physicsClientId=scene.client))]
                report['steps'] = scene.steps
                try:
                    report['final'] = scene.snapshot()
                finally:
                    scene.close()
            report['elapsed_seconds'] = time.monotonic() - started
            (directory / 'report.json').write_text(json.dumps(
                report, indent=2, default=lambda x: x.decode() if isinstance(x, bytes) else str(x),
                allow_nan=False) + '\n')
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--output', type=Path, default=Path('runs'))
    parser.add_argument('--worker', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        return 0 if run_demo(args.worker, args.gui)['status'] == 'passed' else 1
    directory = args.output / ('m8_' + uuid.uuid4().hex)
    directory.mkdir(parents=True)
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    sources = ['hardwares/panda.py', 'softwares/primitives/motion.py',
               'softwares/primitives/gripper.py', 'softwares/tools/manipulation.py',
               'experiments/ball_scoring.py', 'docs/design/M6_PHYSICAL_CONTRACT.md',
               'docs/design/M6_PANDA_ASSETS.json', 'simulate_lab/ball_scene.py', __file__]
    (directory / 'inputs.json').write_text(json.dumps({
        'source_revision': revision,
        'source_hashes': {str(path): hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in sources},
        'asset_reference': 'docs/design/M6_PANDA_ASSETS.json',
        'contract': 'physical_ball_in_bowl_handwritten_v2',
    }, indent=2) + '\n')
    command = [sys.executable, '-m', 'experiments.run_ball_in_bowl', '--worker', str(directory)]
    if args.gui:
        command.append('--gui')
    with (directory / 'worker.log').open('w') as log:
        worker = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
        try:
            code = worker.wait(timeout=60)
        except subprocess.TimeoutExpired:
            worker.kill()
            worker.wait()
            (directory / 'supervisor_failure.json').write_text(json.dumps({
                'status': 'infrastructure_failure', 'reason': '60 second wall deadline; worker killed',
            }) + '\n')
            code = 1
    print(directory)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
