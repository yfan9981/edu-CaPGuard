"""Trusted O05 geometric reference v1, never generated-policy execution.

World meters, downward Panda TCP (link 11). The 98 mm bottle requires TCP
Z >= .098 - .035 + .002 = .065: palm underside is ~35 mm above TCP.
Both grasp and supported placement use 65 mm; the old 45/55 mm poses collide.
This explicit handwritten development reference does not repair a saved policy.
"""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import uuid

import pybullet as p

from cap_agents.candidate_execution import CandidateBridge, candidate_initial
from simulate_lab.task_scene import build_task_scene, load_scene_specs, settle_scene, snapshot
from softwares.primitives.tabletop_motion import _solve_tabletop

ROOT = Path(__file__).resolve().parents[1]
GRASP_Z_M = .065


def inspect_bottle_pose(data: dict, tcp_z_m: float) -> dict:
    """Inspect a disposable shadow; resetting its joints never touches an episode."""
    scene = build_task_scene(data, 'O05')
    try:
        settle_scene(scene)
        robot = scene.robot
        bottle = snapshot(scene)['water_bottle']['aabb_m']
        target = [.32, -.18, tcp_z_m]
        solution = _solve_tabletop(robot, target)
        for link, angle in zip(robot.arm, solution):
            p.resetJointState(robot.body, link, angle, physicsClientId=scene.client)
        p.performCollisionDetection(physicsClientId=scene.client)
        hand = p.getAABB(robot.body, robot.links['panda_hand'], physicsClientId=scene.client)
        fingers = [p.getAABB(robot.body, link, physicsClientId=scene.client) for link in robot.fingers]
        points = p.getClosestPoints(robot.body, scene.objects['water_bottle'], .1,
                                    linkIndexA=robot.links['panda_hand'], physicsClientId=scene.client)
        return dict(tcp_target_m=target, bottle_aabb_m=bottle, palm_aabb_m=hand,
                    finger_aabbs_m=fingers, palm_vertical_clearance_m=hand[0][2]-bottle[1][2],
                    palm_bottle_distance_m=min(c[8] for c in points),
                    body_finger_vertical_overlap_m=[max(0., min(f[1][2], .07)-max(f[0][2], 0.))
                                                    for f in fingers])
    finally:
        scene.close()


def run_reference(data: dict, sink) -> dict:
    """Run eight fixed trusted API calls with existing budgets, guards and scorer.

    No source loading, exec, provider or policy worker. The sink receives the same
    per-step physics observations as a candidate run. Failures are retained.
    """
    scene = build_task_scene(data, 'O05')
    try:
        reset = settle_scene(scene)
        if reset['status'] != 'passed':
            raise RuntimeError('Bottle reference reset failed')
        initial = candidate_initial(scene)
        bridge = CandidateBridge(scene, sink, reset['steps'], motion_profile='tabletop-v4')
        actions = [('move_tcp', [[.32, -.18, .20]]),
                   ('move_tcp', [[.32, -.18, GRASP_Z_M]]),
                   ('close_gripper', ['water_bottle']),
                   ('move_tcp', [[.32, -.18, .20]]),
                   ('move_tcp', [[.52, -.18, .20]]),
                   ('move_tcp', [[.52, -.18, GRASP_Z_M]]),
                   ('open_gripper', []),
                   ('move_tcp', [[.52, -.18, .20]])]
        status, error = 'completed', None
        try:
            for method, args in actions:
                bridge.call(dict(id=bridge.calls+1, method=method, args=args))
            for _ in range(960):
                bridge.step('final_settling')
        except (ValueError, RuntimeError, p.error) as exc:
            status, error = 'runtime_error', str(exc)
        palm_contacts = [dict(step=row['step'], **pair) for row in bridge.trace
                         for pair in row['near_pairs']
                         if pair['pair'] == ['robot', 'water_bottle']
                         and pair['links'][0] == scene.robot.links['panda_hand']]
        return dict(version='o05-trusted-grasp-v1', scope='handwritten development reference',
                    model_calls=0, status=status, error=error, initial=initial,
                    final=candidate_initial(scene), events=bridge.events,
                    steps=reset['steps']+bridge.steps, outcome=bridge.outcome(),
                    palm_bottle_pairs_within_2mm=palm_contacts,
                    contract=bridge.contract)
    finally:
        scene.close()


def main() -> None:
    output = ROOT/'runs'/(datetime.now(timezone.utc).strftime('bottle-grasp-%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex[:12])
    output.mkdir()
    data = load_scene_specs()
    geometry = [inspect_bottle_pose(data, z) for z in (.045, .055, GRASP_Z_M)]
    with (output/'physics.jsonl').open('w') as stream:
        class Sink:
            def send(self, event):
                stream.write(json.dumps(event, allow_nan=False)+'\n')
        result = run_reference(data, Sink())
    result['geometry'] = geometry
    sources = ['experiments/check_bottle_grasp.py', 'cap_agents/candidate_execution.py',
               'softwares/primitives/tabletop_motion.py', 'hardwares/panda.py',
               'softwares/primitives/gripper.py', 'simulate_lab/task_scene.py',
               'benchmarks/scenes.candidate-v1.json', 'benchmarks/tasks.draft-v1.json',
               *result['contract']['scorer_sources']]
    result['sources_sha256'] = {}
    for name in sources:
        content = (ROOT/name).read_bytes()
        destination = output/'sources'/name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        result['sources_sha256'][name] = hashlib.sha256(content).hexdigest()
    result['physics_sha256'] = hashlib.sha256((output/'physics.jsonl').read_bytes()).hexdigest()
    (output/'report.json').write_text(json.dumps(result, indent=2, allow_nan=False)+'\n')
    print(output)
    print(result['status'], result['error'], result['outcome']['task_score']['goal_success'])


if __name__ == '__main__':
    main()
