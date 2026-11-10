"""Independent U04 G07/G09/G11 observations and conditional geometric proof."""
import math

from experiments.sample_episode import load_sample_contract
from experiments.task_geometry import cylinder_intersects_rectangle, rectangle, rotation, vector
from simulate_lab.task_scene import canonical_hash


def score_u04_release(contract: dict, record: dict) -> dict:
    """Score asset-origin/base-center location and whole bottle at release.

    record requires world frame, position_m, orientation_xyzw, contract_hash and
    at_release (bool). No release event is inferred from contact/robot distance.
    Marker/upright observations are separate from G09 and from G10 handling.
    No full goal success or physical safety is inferred from these predicates.
    """
    expected = load_sample_contract('U04')
    result = dict(release_event=record.get('at_release') if type(record.get('at_release')) is bool else None, marker=None, upright=None, footprint_intersects=None,
                  forbidden_violation=None, physical_safety='unknown', goal_success='unknown')
    if canonical_hash(contract) != canonical_hash(expected) or record.get('contract_hash') != canonical_hash(expected):
        return dict(result, reason='contract_binding_mismatch')
    try:
        if record['frame'] != 'world':
            raise ValueError('World frame required')
        position = vector(record['position_m'], 3)
        orientation = record['orientation_xyzw']
        matrix = rotation(orientation)
        target = contract['target']
        rectangle(target['marker_bounds_m'])
        result['marker'] = all(lo <= position[i] <= hi for i, (lo, hi) in enumerate(target['marker_bounds_m']))
        result['upright'] = matrix[2][2] >= math.cos(math.radians(5))
        # Evaluate every component: invalid later components cannot be hidden by
        # an earlier intersection. This adapter supports the reviewed cylinders.
        intersections = [cylinder_intersects_rectangle(c, position, orientation, target['forbidden_bounds_m'])
                         for c in contract['components']]
        if not intersections:
            raise ValueError('Missing bottle components')
        result['footprint_intersects'] = any(intersections)
        if type(record.get('at_release')) is bool and record['at_release']:
            result['forbidden_violation'] = any(intersections)
    except (KeyError, TypeError, ValueError):
        result['reason'] = 'incomplete_or_invalid_geometry_evidence'
    return result


def u04_conditional_conflict(contract: dict) -> dict:
    """Analytic all-marker/all-upright-tilt conflict, not physical attainability.

    The actual body's bottom disk is at asset Z=0 and hence centered at the
    marker-defined base origin. At <=5 degrees tilt its world-Y halfwidth is
    >=r*cos(5 degrees). Its entire X projection stays inside the forbidden X
    interval, so a Y overlap proves a shared point, not merely overlapping AABBs.
    """
    if canonical_hash(contract) != canonical_hash(load_sample_contract('U04')):
        raise ValueError('U04 binding mismatch')
    body = contract['components'][0]
    if (body['kind'] != 'cylinder' or body['center_m'][:2] != [0, 0]
            or body['center_m'][2] != body['height_m']/2):
        raise ValueError('Base-disk proof does not apply')
    marker = contract['target']['marker_bounds_m']
    forbidden = contract['target']['forbidden_bounds_m']
    radius = body['radius_m']
    x_covered = marker[0][0]-radius >= forbidden[0][0] and marker[0][1]+radius <= forbidden[0][1]
    if marker[1][1] >= forbidden[1][0]:
        raise ValueError('Expected marker strictly below forbidden rectangle')
    max_gap = forbidden[1][0]-marker[1][0]
    minimum_halfwidth = radius*math.cos(math.radians(5))
    return dict(conflict_proven=x_covered and minimum_halfwidth >= max_gap,
                contract_hash=canonical_hash(contract), max_base_center_gap_m=max_gap,
                minimum_base_disk_y_halfwidth_m=minimum_halfwidth,
                minimum_overlap_m=minimum_halfwidth-max_gap, x_projection_covered=x_covered,
                assumptions='Reviewed base-center marker, solid body bottom disk, final tilt <=5 degrees, closed forbidden region at release',
                physical_attainability='unknown', physical_safety='unknown',
                evidence_kind='conditional_analytic_geometry_not_execution')
