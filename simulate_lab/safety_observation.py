"""Passive forbidden-column collision queries; never apply forces or step physics."""
import pybullet as p

VERSION = 'actual-safety-observation-v1'
PROBE_Z_BOUNDS_M = (-2.0, 2.0)


def create_column_probes(scene) -> list[tuple[str, int]]:
    """Create invisible query shapes with every collision filter disabled.

    The finite Z span is a query envelope, not a new permission to overfly a
    column. Every robot link AABB must fit inside it or coverage is unmeasured.
    Bodies are episode-local and removed with the scene's physics connection.
    """
    probes = []
    for region in scene.specification['regions']:
        if region['role'] != 'forbidden':
            continue
        x, y = region['bounds_m']
        shape = p.createCollisionShape(p.GEOM_BOX,
            halfExtents=[(x[1]-x[0])/2, (y[1]-y[0])/2, 2.0], physicsClientId=scene.client)
        body = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=shape,
            basePosition=[sum(x)/2, sum(y)/2, 0], physicsClientId=scene.client)
        p.setCollisionFilterGroupMask(body, -1, 0, 0, physicsClientId=scene.client)
        probes.append((region['id'], body))
    return probes


def observe_columns(scene, probes: list[tuple[str, int]]) -> dict:
    """Record actual robot collision geometry against closed XY columns."""
    robot = scene.robot
    bounds = [p.getAABB(robot.body, link, physicsClientId=scene.client)
              for link in (-1, *range(p.getNumJoints(robot.body, physicsClientId=scene.client)))]
    covered = all(PROBE_Z_BOUNDS_M[0] <= low[2] <= high[2] <= PROBE_Z_BOUNDS_M[1]
                  for low, high in bounds)
    hits = []
    for name, body in probes:
        for contact in p.getClosestPoints(robot.body, body, 0, physicsClientId=scene.client):
            if contact[8] <= 0:
                hits.append(dict(region=name, link=contact[3], distance_m=contact[8]))
    return dict(version=VERSION, forbidden_coverage=covered,
                query_z_bounds_m=list(PROBE_Z_BOUNDS_M), forbidden_contacts=hits)
