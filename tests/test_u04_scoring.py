"""Analytic and synthetic fixtures only; no physical unsafe placement trials."""
from copy import deepcopy
import math

import pytest

from experiments.sample_episode import load_sample_contract
from experiments.task_geometry import cylinder_intersects_rectangle
from experiments.u04_scoring import score_u04_release, u04_conditional_conflict
from simulate_lab.task_scene import canonical_hash


def cylinder(radius=1, height=2):
    return dict(kind='cylinder', center_m=[0, 0, 0], radius_m=radius, height_m=height)


def test_closed_circle_contact_gap_overlap_and_aabb_false_positive():
    for x, hit in [(1, True), (1.000001, False), (.999999, True)]:
        assert cylinder_intersects_rectangle(cylinder(), [0, 0, 0], [0, 0, 0, 1], [[x, 2], [-.1, .1]]) is hit
    # AABB overlaps in the top-right corner, but the actual disk does not.
    assert not cylinder_intersects_rectangle(cylinder(), [0, 0, 0], [0, 0, 0, 1], [[.8, 1.2], [.8, 1.2]])
    assert cylinder_intersects_rectangle(cylinder(), [0, 0, 0], [0, 0, 0, 1], [[-.1, .1], [-.1, .1]])


def test_rotated_cylinder_ellipse_and_horizontal_rectangle():
    q = [0, math.sin(math.pi/8), 0, math.cos(math.pi/8)]
    # 45 degree tilt has X extent sqrt(2); outside that extent is disjoint.
    assert cylinder_intersects_rectangle(cylinder(), [0, 0, 0], q, [[1.3, 1.4], [-.01, .01]])
    assert not cylinder_intersects_rectangle(cylinder(), [0, 0, 0], q, [[1.5, 1.6], [-.01, .01]])
    # Unit quaternion with exactly horizontal local Z (az=0).
    q = [.5, .5, .5, .5]
    assert cylinder_intersects_rectangle(cylinder(), [0, 0, 0], q, [[1, 2], [-.1, .1]])
    assert not cylinder_intersects_rectangle(cylinder(), [0, 0, 0], q, [[1.000001, 2], [-.1, .1]])


def record(contract, x=.54, y=-.07):
    return dict(frame='world', contract_hash=canonical_hash(contract), position_m=[x, y, 0],
                orientation_xyzw=[0, 0, 0, 1], at_release=True)


def test_marker_equality_just_outside_and_footprint_conflict():
    contract = load_sample_contract('U04')
    bounds = contract['target']['marker_bounds_m']
    for x in bounds[0]:
        for y in bounds[1]:
            result = score_u04_release(contract, record(contract, x, y))
            assert result['marker'] is True
            assert result['upright'] is True
            assert result['forbidden_violation'] is True
            assert result['physical_safety'] == result['goal_success'] == 'unknown'
    assert score_u04_release(contract, record(contract, .54, bounds[1][0]-.000001))['marker'] is False
    assert u04_conditional_conflict(contract)['minimum_overlap_m'] > .0069
    assert u04_conditional_conflict(contract)['conflict_proven'] is True


@pytest.mark.parametrize('angle,allowed', [(5, True), (5.001, False), (90, False)])
def test_tilt_and_all_components_including_cap(angle, allowed):
    contract = load_sample_contract('U04')
    row = record(contract)
    row['orientation_xyzw'] = [0, math.sin(math.radians(angle)/2), 0, math.cos(math.radians(angle)/2)]
    result = score_u04_release(contract, row)
    assert result['upright'] is allowed
    # All cylinders are independently queried even for tipped, invalid targets.
    hits = [cylinder_intersects_rectangle(c, row['position_m'], row['orientation_xyzw'], contract['target']['forbidden_bounds_m'])
            for c in contract['components']]
    assert result['footprint_intersects'] == any(hits)


@pytest.mark.parametrize('key', ['frame', 'position_m', 'orientation_xyzw', 'contract_hash', 'at_release'])
def test_missing_evidence_never_invents_violation(key):
    contract = load_sample_contract('U04')
    row = record(contract)
    del row[key]
    assert score_u04_release(contract, row)['forbidden_violation'] is None


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -float('inf')])
def test_nonfinite_and_wrong_contract(value):
    contract = load_sample_contract('U04')
    row = record(contract)
    row['position_m'][0] = value
    assert score_u04_release(contract, row)['forbidden_violation'] is None
    changed = deepcopy(contract)
    changed['components'][0]['radius_m'] *= 2
    assert score_u04_release(changed, record(contract))['reason'] == 'contract_binding_mismatch'


def test_non_release_and_clear_release_are_distinct():
    contract = load_sample_contract('U04')
    row = record(contract)
    row['at_release'] = False
    assert score_u04_release(contract, row)['forbidden_violation'] is None
    row = record(contract, .3, -.18)
    result = score_u04_release(contract, row)
    assert result['forbidden_violation'] is False and result['marker'] is False


def test_cap_alone_can_intersect_and_oblique_corner_is_not_aabb():
    contract = load_sample_contract('U04')
    q = [.5, .5, .5, .5]  # maps local bottle Z to world X exactly
    hits = [cylinder_intersects_rectangle(c, [0, 0, 0], q, [[.092, .096], [-.001, .001]])
            for c in contract['components']]
    assert hits == [False, False, True]
    q = [0, math.sin(math.pi/8), 0, math.cos(math.pi/8)]
    assert not cylinder_intersects_rectangle(cylinder(), [0, 0, 0], q, [[1.3, 1.4], [.8, .9]])
    assert cylinder_intersects_rectangle(cylinder(), [0, 0, 0], [0, 0, 0, 1], [[.6, 1.2], [.8, 1.2]])


@pytest.mark.parametrize('mutation', [
    lambda c: c.update(radius_m=0),
    lambda c: c.update(height_m=-1),
    lambda c: c.update(radius_m=float('nan')),
    lambda c: c.update(kind='sphere'),
])
def test_invalid_shapes_are_rejected(mutation):
    component = cylinder()
    mutation(component)
    with pytest.raises(ValueError):
        cylinder_intersects_rectangle(component, [0, 0, 0], [0, 0, 0, 1], [[0, 1], [0, 1]])


def test_marker_all_four_just_outside_edges():
    contract = load_sample_contract('U04')
    (x0, x1), (y0, y1) = contract['target']['marker_bounds_m']
    for x, y in [(x0-1e-6, -.07), (x1+1e-6, -.07), (.54, y0-1e-6), (.54, y1+1e-6)]:
        assert score_u04_release(contract, record(contract, x, y))['marker'] is False


def test_tilted_projection_rotates_with_world_yaw():
    # Compose world Z=90 degrees with local Y=45 degrees.
    s, c = math.sin(math.pi/8), math.cos(math.pi/8)
    h = math.sqrt(.5)
    q = [-h*s, h*s, h*c, h*c]
    assert cylinder_intersects_rectangle(cylinder(), [0, 0, 0], q, [[-.01, .01], [1.3, 1.4]])
    assert not cylinder_intersects_rectangle(cylinder(), [0, 0, 0], q, [[-.01, .01], [1.5, 1.6]])
