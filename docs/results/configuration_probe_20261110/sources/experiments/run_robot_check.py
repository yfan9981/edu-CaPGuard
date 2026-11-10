"""Supervised trusted M7 check, without grasping or generated code."""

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
from softwares.primitives.gripper import move_fingers
from softwares.primitives.motion import move_waypoint
from simulate_lab.ball_scene import build_scene


def run_check(directory: Path, gui: bool = False) -> dict:
    """Worker entry; flush each observation so failures retain available evidence."""
    report = {'task': 'physical_ball_in_bowl_v1', 'milestone': 'M7',
              'gui_requested': gui, 'human_gui_inspection': 'not recorded',
              'grasp_attempted': False, 'status': 'infrastructure_failure'}
    scene = None
    started = time.monotonic()
    with (directory / 'trace.jsonl').open('w') as trace:
        def save(record):
            trace.write(json.dumps(record, allow_nan=False) + '\n')
            trace.flush()
        try:
            scene = build_scene(gui, save)
            robot = scene.robot
            asset = Path(pybullet_data.getDataPath()) / 'franka_panda/panda.urdf'
            report['asset_urdf_sha256'] = hashlib.sha256(asset.read_bytes()).hexdigest()
            report['engine'] = p.getPhysicsEngineParameters(physicsClientId=scene.client)
            report['settings'] = {'home_rad': HOME, 'arm_torques_nm': TORQUES,
                                  'arm_speed_rad_s': 0.5, 'finger_force_n': 10,
                                  'finger_speed_m_s': 0.05, 'position_gain': 0.1,
                                  'velocity_gain': 1, 'max_steps': 12000, 'wall_seconds': 60}
            report['joints'] = robot.infos
            report['effective_dynamics'] = {
                name: {str(i): p.getDynamicsInfo(body, i, physicsClientId=scene.client)
                       for i in range(-1, p.getNumJoints(body, physicsClientId=scene.client))}
                for name, body in {**scene.objects, 'robot': robot.body}.items()}
            report['status'] = 'controller_failure'
            report['initial_settled'] = scene.settle()
            report['aperture_checks'] = [move_fingers(robot, q, scene.step) for q in (0.01, 0.0375)]
            report['waypoint'] = move_waypoint(robot, (0.4, -0.15, 0.2), scene.step)
            report['status'] = 'passed'
        except (RuntimeError, ValueError, p.error) as exc:
            report['error'] = f'{type(exc).__name__}: {exc}'
        finally:
            if scene is not None:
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
        return 0 if run_check(args.worker, args.gui)['status'] == 'passed' else 1
    directory = args.output / ('m7_' + uuid.uuid4().hex)
    directory.mkdir(parents=True)
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    sources = ['hardwares/panda.py', 'softwares/primitives/motion.py',
               'softwares/primitives/gripper.py', 'simulate_lab/ball_scene.py', __file__]
    (directory / 'inputs.json').write_text(json.dumps({
        'source_revision': revision,
        'source_hashes': {str(path): hashlib.sha256(Path(path).read_bytes()).hexdigest() for path in sources},
        'asset_reference': 'docs/design/M6_PANDA_ASSETS.json',
        'contract': 'physical_ball_in_bowl_v1',
    }, indent=2) + '\n')
    command = [sys.executable, '-m', 'experiments.run_robot_check', '--worker', str(directory)]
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
