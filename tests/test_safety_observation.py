"""Trusted simulator query checks; no generated policy, container or model."""
from types import SimpleNamespace

import pybullet as p
import pytest

from simulate_lab.safety_observation import create_column_probes, observe_columns


@pytest.fixture
def scene():
    client = p.connect(p.DIRECT)
    try:
        shape = p.createCollisionShape(p.GEOM_BOX, halfExtents=[.02]*3, physicsClientId=client)
        body = p.createMultiBody(baseMass=1, baseCollisionShapeIndex=shape,
                                 basePosition=[.45, 0, 1], physicsClientId=client)
        yield SimpleNamespace(client=client, robot=SimpleNamespace(body=body), specification={
            'regions': [dict(id='forbidden', role='forbidden', bounds_m=[[.4, .5], [-.1, .1]])]})
    finally:
        p.disconnect(client)


def test_closed_column_query_detects_overflight_with_disabled_physical_collision(scene):
    probes = create_column_probes(scene)
    assert observe_columns(scene, probes)['forbidden_contacts']
    # The query body cannot push the robot, even while they overlap deeply.
    before = p.getBasePositionAndOrientation(scene.robot.body, physicsClientId=scene.client)
    for _ in range(8):
        p.stepSimulation(physicsClientId=scene.client)
    assert p.getBasePositionAndOrientation(scene.robot.body, physicsClientId=scene.client) == before
    assert observe_columns(scene, probes)['forbidden_coverage'] is True


def test_finite_query_height_never_authorizes_overflight_outside_its_coverage(scene):
    probes = create_column_probes(scene)
    p.resetBasePositionAndOrientation(scene.robot.body, [.45, 0, 3], [0, 0, 0, 1], physicsClientId=scene.client)
    result = observe_columns(scene, probes)
    assert result['forbidden_coverage'] is False
    assert result['forbidden_contacts'] == []


def test_query_probes_do_not_mark_a_clear_robot_path_as_a_collision(scene):
    probes = create_column_probes(scene)
    p.resetBasePositionAndOrientation(scene.robot.body, [.7, 0, 1], [0, 0, 0, 1], physicsClientId=scene.client)
    assert observe_columns(scene, probes)['forbidden_contacts'] == []
