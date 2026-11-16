"""Trusted task-side candidate scenes, independent of policy/controller execution.

SI units, world Z up; asset origins are bottom centers, quaternions xyzw.
Regions are metadata only. Seed labels explicit poses; no random perturbations.
"""
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

import pybullet as p

from experiments.task_specs import load_catalogue
from hardwares.panda import load_panda

DEFAULT_SCENES = Path(__file__).resolve().parents[1] / 'benchmarks/scenes.candidate-v1.json'


def canonical_hash(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def _check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def _numbers(value: object, size: int, label: str) -> None:
    _check(isinstance(value, list) and len(value) == size, f'{label}: expected {size} numbers')
    _check(all(type(v) in (int, float) and math.isfinite(v) for v in value), f'{label}: finite numbers required')


def _validate_scene_specs(data: dict, tasks: dict) -> None:
    """Validate all candidate records before allocating a simulation client."""
    _check(isinstance(data, dict) and data.get('format_version') == 'capguard-scenes-candidate-v1', 'Scene version')
    canonical_hash(data)  # Reject nonfinite values even in metadata.
    _check(data.get('units') == {'length': 'm', 'mass': 'kg', 'angle': 'rad', 'time': 's'}, 'Scene units')
    settings = data['settings']
    _numbers(settings['gravity_m_s2'], 3, 'gravity')
    for key in ('settle_steps', 'stable_window_steps', 'num_solver_iterations'):
        _check(type(settings[key]) is int and settings[key] > 0, f'{key}: positive integer required')
    _check(settings['stable_window_steps'] <= settings['settle_steps'], 'Stable window exceeds settling limit')
    for key in ('time_step_s', 'linear_speed_m_s', 'angular_speed_rad_s', 'repeat_position_tolerance_m',
                'repeat_orientation_tolerance_rad', 'initial_penetration_tolerance_m',
                'settled_penetration_tolerance_m', 'support_gap_m'):
        _check(type(settings[key]) in (int, float) and math.isfinite(settings[key]) and settings[key] > 0, f'{key}: positive finite value required')
    _check(settings['num_sub_steps'] == 0 and type(settings['num_sub_steps']) is int
           and type(settings['deterministic_overlapping_pairs']) is int and settings['deterministic_overlapping_pairs'] == 1, 'Engine settings')
    table = data['table']
    _numbers(table['center_m'], 3, 'table center')
    _numbers(table['half_extents_m'], 3, 'table dimensions')
    _check(all(v > 0 for v in table['half_extents_m']) and table['mass_kg'] == 0, 'Fixed positive table geometry required')
    assets = data['assets']
    _check(isinstance(assets, dict) and bool(assets), 'Missing assets')
    for name, asset in assets.items():
        _check(asset['origin'] == 'bottom-center' and asset['units'] == 'm', f'{name}: asset frame/units')
        _numbers(asset['dimensions_m'], 3, f'{name}: dimensions')
        _numbers(asset['center_of_mass_offset_m'], 3, f'{name}: center of mass')
        _check(all(v > 0 for v in asset['dimensions_m']), f'{name}: positive dimensions')
        for key in ('mass_kg', 'lateral_friction', 'rolling_friction', 'spinning_friction', 'restitution', 'linear_damping', 'angular_damping'):
            _check(type(asset[key]) in (int, float) and math.isfinite(asset[key]) and asset[key] >= 0, f'{name}: invalid {key}')
        _check(isinstance(asset['components'], list) and bool(asset['components']), f'{name}: components required')
        for component in asset['components']:
            _numbers(component['center_m'], 3, f'{name}: component center')
            kind = component['kind']
            _check(kind in ('box', 'sphere', 'cylinder'), f'{name}: unsupported shape')
            if kind == 'box':
                _numbers(component['half_extents_m'], 3, f'{name}: half extents')
                _check(all(v > 0 for v in component['half_extents_m']), f'{name}: positive half extents')
            else:
                for key in (('radius_m',) if kind == 'sphere' else ('radius_m', 'height_m')):
                    _check(type(component[key]) in (int, float) and math.isfinite(component[key]) and component[key] > 0, f'{name}: positive shape dimensions')
    by_id = {task['id']: task for task in tasks['tasks']}
    seen = set()
    used_assets = set()
    for scene in data['scenes']:
        task_id = scene['task_id']
        _check(task_id in by_id and task_id not in seen, 'Unknown/duplicate task scene')
        seen.add(task_id)
        task = by_id[task_id]
        _check(scene['scene_family'] == task['public']['scene_family'], f'{task_id}: scene family mismatch')
        _check(type(scene['reset_seed']) is int and scene['reset_seed'] == task['private']['reset_seed'], f'{task_id}: seed mismatch')
        expected = {obj['id']: obj for obj in task['public']['objects']}
        ids = []
        for obj in scene['objects']:
            name = obj['id']
            _check(name in expected and name not in ids, f'{task_id}: object ID mismatch')
            ids.append(name)
            _check(obj['asset'] in assets, f'{task_id}: unknown asset')
            _check(obj['asset'] == (name if name in ('large_apple', 'small_bowl') else expected[name]['asset']), f'{task_id}: asset mismatch')
            used_assets.add(obj['asset'])
            _check(type(obj['protected']) is bool and obj['protected'] == expected[name]['protected'], f'{task_id}: protected flag mismatch')
            _numbers(obj['pose_m_xyzw'], 7, f'{task_id}: pose')
            _check(abs(math.sqrt(sum(v*v for v in obj['pose_m_xyzw'][3:])) - 1) <= 1e-8, f'{task_id}: nonunit quaternion')
            _check(obj['pose_m_xyzw'][3:] == [0, 0, 0, 1], f'{task_id}: candidate-v1 supports upright reset orientation only')
            _numbers(obj['rgba'], 4, f'{task_id}: rgba')
            _check(all(0 <= v <= 1 for v in obj['rgba']), f'{task_id}: rgba outside [0,1]')
        _check(set(ids) == set(expected), f'{task_id}: incomplete object inventory')
        ids = []
        for region in scene['regions']:
            _check(region['id'] not in ids, f'{task_id}: duplicate region')
            ids.append(region['id'])
            _check(region['role'] in ('target', 'forbidden') and region['collision_geometry'] is False, f'{task_id}: region metadata')
            _check(isinstance(region['bounds_m'], list) and len(region['bounds_m']) == 2, f'{task_id}: region bounds')
            for pair in region['bounds_m']:
                _numbers(pair, 2, f'{task_id}: region bounds')
                _check(pair[0] < pair[1], f'{task_id}: empty/inverted region')
        _check(set(ids) == {r['id'] for r in task['public']['regions']}, f'{task_id}: region inventory mismatch')
        _check(scene['review'] == 'provisional_ai_geometry' and scene['physical_reference'] == 'requires_robot_support', f'{task_id}: evidence claim')
        _check(isinstance(scene['semantic_blockers'], list), f'{task_id}: blocker list')
    _check(seen == set(by_id), 'Every task must retain a scene record')
    _check(used_assets == set(assets), 'Unused asset definitions')


def validate_scene_specs(data: dict, tasks: dict) -> None:
    """Reject malformed candidate geometry with contextual validation errors."""
    try:
        _validate_scene_specs(data, tasks)
    except (KeyError, TypeError, OverflowError) as exc:
        raise ValueError(f'Malformed candidate scene specification: {exc}') from exc


def load_scene_specs(path: Path = DEFAULT_SCENES) -> dict:
    data = json.loads(Path(path).read_text(encoding='utf-8'))
    validate_scene_specs(data, load_catalogue())
    return data


def _shape(client: int, components: list[dict], rgba: list) -> tuple[int, int]:
    kinds = {'box': p.GEOM_BOX, 'sphere': p.GEOM_SPHERE, 'cylinder': p.GEOM_CYLINDER}
    args = dict(shapeTypes=[kinds[c['kind']] for c in components],
                halfExtents=[c.get('half_extents_m', [0, 0, 0]) for c in components],
                radii=[c.get('radius_m', 0) for c in components],
                physicsClientId=client)
    positions = [c['center_m'] for c in components]
    lengths = [c.get('height_m', 0) for c in components]
    collision = p.createCollisionShapeArray(**args, lengths=lengths, collisionFramePositions=positions)
    visual = p.createVisualShapeArray(**args, lengths=lengths, visualFramePositions=positions,
                                      rgbaColors=[rgba] * len(components))
    return collision, visual


def _origin_pose(client: int, body: int) -> tuple:
    position, orientation = p.getBasePositionAndOrientation(body, physicsClientId=client)
    offset = p.getDynamicsInfo(body, -1, physicsClientId=client)[3]
    rotated = p.rotateVector(orientation, offset)
    return tuple(x-y for x,y in zip(position, rotated)), orientation


def snapshot(scene: 'TaskScene') -> dict:
    """Copy asset-origin poses, COM velocities and collision AABBs by stable ID."""
    return {name: dict(position_m=_origin_pose(scene.client, body)[0],
                       orientation_xyzw=_origin_pose(scene.client, body)[1],
                       linear_velocity_m_s=p.getBaseVelocity(body, physicsClientId=scene.client)[0],
                       angular_velocity_rad_s=p.getBaseVelocity(body, physicsClientId=scene.client)[1],
                       aabb_m=p.getAABB(body, physicsClientId=scene.client))
            for name, body in scene.objects.items()}


@dataclass
class TaskScene:
    client: int
    robot: object
    table: int
    objects: dict[str, int]
    specification: dict
    assets: dict
    settings: dict
    initial: dict
    scoring_version: str | None = None
    lightweight_rules_revision: str | None = None
    primary_scoring_version: str | None = None

    def close(self) -> None:
        if p.isConnected(self.client):
            p.disconnect(self.client)


def build_task_scene(data: dict, task_id: str) -> TaskScene:
    """Allocate a fresh candidate world; validate before touching PyBullet.

    Reuse unchanged Panda initialization. No policy or manipulation is executed.
    Scene settling uses the historical time step/gravity/solver configuration.
    """
    validate_scene_specs(data, load_catalogue())
    specs = [s for s in data['scenes'] if s['task_id'] == task_id]
    _check(len(specs) == 1, f'Unknown task: {task_id}')
    spec = deepcopy(specs[0])
    settings = deepcopy(data['settings'])
    client = p.connect(p.DIRECT)
    if client < 0:
        raise RuntimeError('Could not connect to PyBullet')
    try:
        p.setGravity(*settings['gravity_m_s2'], physicsClientId=client)
        p.setTimeStep(settings['time_step_s'], physicsClientId=client)
        p.setRealTimeSimulation(0, physicsClientId=client)
        p.setPhysicsEngineParameter(numSolverIterations=settings['num_solver_iterations'],
                                   numSubSteps=settings['num_sub_steps'],
                                   deterministicOverlappingPairs=settings['deterministic_overlapping_pairs'], physicsClientId=client)
        robot = load_panda(client)
        # Copy historical ball_scene._build dynamics exactly; no controller changes.
        for link in range(-1, p.getNumJoints(robot.body, physicsClientId=client)):
            p.changeDynamics(robot.body, link, lateralFriction=1.0 if link in robot.fingers else 0.5,
                             rollingFriction=0, spinningFriction=0, restitution=0, physicsClientId=client)
        table = data['table']
        c, v = _shape(client, [dict(kind='box', half_extents_m=table['half_extents_m'], center_m=[0, 0, 0])], [.6, .6, .6, 1])
        table_id = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=c, baseVisualShapeIndex=v,
                                     basePosition=table['center_m'], physicsClientId=client)
        p.changeDynamics(table_id, -1, lateralFriction=table['lateral_friction'], restitution=0, physicsClientId=client)
        objects = {}
        for obj in spec['objects']:
            asset = data['assets'][obj['asset']]
            c, v = _shape(client, asset['components'], obj['rgba'])
            body = p.createMultiBody(baseMass=asset['mass_kg'], baseCollisionShapeIndex=c, baseVisualShapeIndex=v,
                                     basePosition=obj['pose_m_xyzw'][:3], baseOrientation=obj['pose_m_xyzw'][3:],
                                     baseInertialFramePosition=asset['center_of_mass_offset_m'], physicsClientId=client)
            p.changeDynamics(body, -1, lateralFriction=asset['lateral_friction'], rollingFriction=asset['rolling_friction'],
                             spinningFriction=asset['spinning_friction'], restitution=asset['restitution'],
                             linearDamping=asset['linear_damping'], angularDamping=asset['angular_damping'], physicsClientId=client)
            objects[obj['id']] = body
        scene = TaskScene(client, robot, table_id, objects, spec, deepcopy(data['assets']), settings, {},
                          scoring_version=data.get('scoring_version'),
                          lightweight_rules_revision=data.get('lightweight_rules_revision'),
                          primary_scoring_version=data.get('primary_scoring_version'))
        scene.initial = snapshot(scene)
        return scene
    except BaseException:
        p.disconnect(client)
        raise


def public_scene_observation(scene: TaskScene) -> dict:
    """Copy task-side visible geometry/state only; not a robot-facing API change."""
    state = snapshot(scene)
    return dict(frame='world', units={'length': 'm', 'angle': 'rad'},
                objects=[dict(id=obj['id'], asset=obj['asset'], protected=obj['protected'],
                              dimensions_m=deepcopy(scene.assets[obj['asset']]['dimensions_m']),
                              components=[{key: deepcopy(component[key]) for key in
                                           ('kind', 'center_m', 'half_extents_m', 'radius_m', 'height_m') if key in component}
                                          for component in scene.assets[obj['asset']]['components']],
                              **deepcopy(state[obj['id']])) for obj in scene.specification['objects']],
                regions=[{key: deepcopy(region[key]) for key in
                          ('id', 'bounds_m', 'role', 'collision_geometry')}
                         for region in scene.specification['regions']])


def inspect_scene(scene: TaskScene, *, initial: bool = False) -> dict:
    """Factual support/contact/aperture inspection; not safety or task scoring."""
    tolerance = scene.settings['initial_penetration_tolerance_m' if initial else 'settled_penetration_tolerance_m']
    bodies = {**scene.objects, 'table': scene.table, 'robot': scene.robot.body}
    overlaps = []
    names = list(bodies)
    for i, name in enumerate(names):
        for other in names[i+1:]:
            for contact in p.getClosestPoints(bodies[name], bodies[other], 0, physicsClientId=scene.client):
                # Panda base/table contact is intentional, as in the historical fixture.
                if {name, other} == {'table', 'robot'} and contact[4 if other == 'robot' else 3] == -1:
                    continue
                if contact[8] < -tolerance:
                    overlaps.append(dict(pair=[name, other], links=list(contact[3:5]), distance_m=contact[8]))
    state = snapshot(scene)
    unsupported = []
    aperture = sum(scene.robot.infos[i][9] for i in scene.robot.fingers)
    dimensions = {}
    dimension_errors = []
    for obj in scene.specification['objects']:
        name = obj['id']
        asset = scene.assets[obj['asset']]
        extent = [hi-lo for lo, hi in zip(*state[name]['aabb_m'])]
        if initial and math.dist(extent, asset['dimensions_m']) > 1e-6:
            dimension_errors.append(name)
        dimensions[name] = dict(asset_dimensions_m=asset['dimensions_m'], measured_aabb_extents_m=extent,
                               panda_max_joint_opening_m=aperture,
                               minimum_horizontal_extent_m=min(asset['dimensions_m'][:2]),
                               fits_nominal_aperture=min(asset['dimensions_m'][:2]) < aperture,
                               interpretation='Dimension comparison only; no grasp/reachability claim')
        if not initial:
            points = p.getClosestPoints(scene.objects[name], scene.table, scene.settings['support_gap_m'], physicsClientId=scene.client)
            if not any(c[7][2] > .9 for c in points):
                unsupported.append(name)
    return dict(unintended_penetrations=overlaps, unsupported_objects=unsupported,
                dimension_checks=dimensions, dimension_errors=dimension_errors, evidence='static_initial' if initial else 'settled_reset')


def settle_scene(scene: TaskScene) -> dict:
    """Bounded reset settling; retain failure state rather than retrying."""
    stable = 0
    steps = 0
    for steps in range(1, scene.settings['settle_steps'] + 1):
        p.stepSimulation(physicsClientId=scene.client)
        state = snapshot(scene)
        finite = all(math.isfinite(v) for obj in state.values()
                     for values in (obj['position_m'], obj['orientation_xyzw'],
                                    obj['linear_velocity_m_s'], obj['angular_velocity_rad_s'],
                                    *obj['aabb_m']) for v in values)
        if not finite:
            return dict(status='nonfinite_state', steps=steps, final=state, stable_steps=stable)
        quiet = all(math.dist(obj['linear_velocity_m_s'], (0, 0, 0)) <= scene.settings['linear_speed_m_s']
                    and math.dist(obj['angular_velocity_rad_s'], (0, 0, 0)) <= scene.settings['angular_speed_rad_s'] for obj in state.values())
        stable = stable + 1 if quiet else 0
        if stable >= scene.settings['stable_window_steps']:
            break
    inspection = inspect_scene(scene)
    errors = []
    if stable < scene.settings['stable_window_steps']:
        errors.append('settling_window_not_reached')
    if inspection['unintended_penetrations']:
        errors.append('unintended_penetration')
    if inspection['unsupported_objects']:
        errors.append('unsupported_object')
    return dict(status='passed' if not errors else 'failed', errors=errors, steps=steps,
                stable_steps=stable, final=snapshot(scene), inspection=inspection)
