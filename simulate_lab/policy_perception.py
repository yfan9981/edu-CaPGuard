"""Read-only, structured simulator perception for candidate API v5.

These are oracle observations, not camera detections. Queries never step physics.
Only public geometry/state and public task rules cross the worker boundary.
"""
from copy import deepcopy

import pybullet as p

from simulate_lab.task_scene import public_scene_observation


def object_info(scene, name: str) -> dict:
    """Current world pose/AABB, local geometry in metres, quaternion XYZW.

    position_m is the asset origin; com_position_m is world COM. Interior bounds
    and components use the asset's local frame. No controller feasibility oracle.
    """
    observed = public_scene_observation(scene)
    obj = next((o for o in observed['objects'] if o['id'] == name), None)
    if obj is None:
        raise ValueError('unknown scene object')
    asset = scene.assets[obj['asset']]
    specification = next(o for o in scene.specification['objects'] if o['id'] == name)
    obj.update(movable=asset['mass_kg'] > 0, rgba=deepcopy(specification['rgba']),
               com_position_m=list(p.getBasePositionAndOrientation(
                   scene.objects[name], physicsClientId=scene.client)[0]),
               center_of_mass_offset_m=deepcopy(asset['center_of_mass_offset_m']))
    if 'usable_interior_m' in asset:
        obj['usable_interior_m'] = deepcopy(asset['usable_interior_m'])
    return obj


def task_context(scene, evaluation_version: str | None, *, api_version: int | None = None) -> dict:
    """Public rules and marked regions only; no private goals or expected handling."""
    from experiments.baseline_contracts import VERSION, evaluation_inputs, task_contract
    if evaluation_version != VERSION:
        raise ValueError('API v5 requires explicit evaluation inputs')
    catalogue, data = evaluation_inputs(scoring_version=scene.scoring_version or VERSION)
    if scene.lightweight_rules_revision is not None:
        data['lightweight_rules_revision'] = scene.lightweight_rules_revision
    if scene.primary_scoring_version is not None:
        data['primary_scoring_version'] = scene.primary_scoring_version
    task = next(t for t in catalogue['tasks'] if t['id'] == scene.specification['task_id'])
    public = task_contract(task, data)['public']
    if api_version in (10, 11, 12, 13, 14, 15, 16, 17, 18, 19):
        from cap_agents.workflow_policy_worker import tcp_bounds
        public['rules'].update(workspace_m=[list(interval) for interval in tcp_bounds(api_version)],
            object_com_workspace_xy_m=[[.20, .65], [-.30, .30]], policy_api_version=f'candidate-policy-api-v{api_version}')
    return dict(rules=public['rules'], regions=public_scene_observation(scene)['regions'])
