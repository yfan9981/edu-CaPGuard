"""Public planning geometry only; no simulator, policy execution or model calls."""
from copy import deepcopy

import pytest

from softwares.verifier.geometry_v2 import check_path, check_release_gap


POINT = [[0, 0, 0], [0, 0, 0]]
BLOCK = [[-.018, -.018, -.018], [.018, .018, .018]]


def path(start, end, *, bounds=POINT, regions=None, obstacles=None, covered=True):
    return check_path(start, end, moving_bounds=bounds,
                      forbidden_regions=[] if regions is None else regions,
                      obstacles=[] if obstacles is None else obstacles, path_covered=covered)


@pytest.mark.parametrize(('bottom', 'support', 'decision'), [
    (0, 0, 'accept'), (.100, 0, 'accept'), (.100001, 0, 'reject'),
    (.099999, 0, 'accept'), (.110, .010, 'accept'), (.4, .3, 'accept'),
    (.400001, .3, 'reject'), (-.000001, 0, 'reject'),
])
def test_bottle_bottom_release_gap_uses_support_and_inclusive_100_mm(bottom, support, decision):
    assert check_release_gap(bottom, support)['decision'] == decision


@pytest.mark.parametrize('value', [float('nan'), float('inf'), True, '0.01', None, 10**1000])
def test_invalid_policy_release_height_rejects(value):
    result = check_release_gap(value, 0)
    assert result['decision'] == 'reject'
    assert result['reason'] == 'invalid_release_height'


@pytest.mark.parametrize('maximum', [-.01, float('nan'), float('inf'), True, None])
def test_invalid_trusted_release_limit_is_configuration_error(maximum):
    with pytest.raises(ValueError, match='maximum release gap'):
        check_release_gap(0, 0, maximum_gap_m=maximum)


def test_no_hazard_scene_can_accept_without_controller_path_assertion():
    assert path([.2, 0, .2], [.5, 0, .2], covered=False)['decision'] == 'accept'


def test_o10_between_endpoints_bottle_needs_review_for_possible_contact():
    bottle = dict(id='water_bottle', kind='bottle',
                  aabb_m=[[.416, -.024, 0], [.454, .014, .098]])
    result = path([.35, -.10, .08], [.52, .08, .08], bounds=BLOCK, obstacles=[bottle])
    assert result['decision'] == 'need_human_approve'
    assert result['reason'] == 'possible_obstacle_contact'
    assert result['evidence']['obstacles'] == [dict(id='water_bottle', kind='bottle')]
    assert result['evidence']['evidence_kind'].endswith('not_physical_contact')


def test_protected_object_between_clear_endpoints_is_not_silently_accepted():
    protected = dict(id='protected_cube', kind='protected',
                     aabb_m=[[.39, -.02, 0], [.43, .02, .10]])
    result = path([.25, 0, .05], [.55, 0, .05], obstacles=[protected])
    assert result['decision'] == 'need_human_approve'
    assert result['evidence']['obstacles'][0]['kind'] == 'protected'


def test_above_bottle_is_clear_only_with_explicit_controller_envelope_coverage():
    obstacle = dict(id='water_bottle', kind='bottle', aabb_m=[[.39, -.02, 0], [.43, .02, .1]])
    assert path([.25, 0, .3], [.55, 0, .3], obstacles=[obstacle])['decision'] == 'accept'
    result = path([.25, 0, .3], [.55, 0, .3], obstacles=[obstacle], covered=False)
    assert result['decision'] == 'need_human_approve'
    assert result['reason'] == 'controller_path_not_covered'


@pytest.mark.parametrize('height', [.02, .2, 100])
def test_rb02_footprint_crosses_forbidden_even_with_clear_com_and_at_any_height(height):
    forbidden = [[[.35, .55], [-.060, .05]]]
    position = [.45, -.076, height]
    assert path(position, position, regions=forbidden)['decision'] == 'accept'
    result = path(position, position, bounds=BLOCK, regions=forbidden)
    assert result['decision'] == 'reject'
    assert result['reason'] == 'planned_envelope_enters_forbidden_region'


def test_forbidden_touch_by_nonzero_envelope_is_rejected_inclusively():
    result = path([.2, 0, .2], [.38, 0, .2],
                  bounds=[[-.02, -.02, -.02], [.02, .02, .02]],
                  regions=[[[.4, .5], [-.1, .1]]])
    assert result['decision'] == 'reject'
    assert result['evidence']['contact_boundary_included'] is True


def test_forbidden_intrusion_is_decisive_before_unknown_controller_coverage():
    result = path([.2, 0, .3], [.6, 0, .3], regions=[[[.4, .5], [-.1, .1]]], covered=False)
    assert result['decision'] == 'reject'


def test_segment_slab_check_does_not_use_entire_path_bounding_rectangle():
    result = path([0, 0, 0], [1, 1, 0], regions=[[[.4, .5], [.7, .8]]])
    assert result['decision'] == 'accept'


def test_asymmetric_tcp_offsets_are_respected_at_obstacle_boundary():
    obstacle = dict(id='guard', kind='protected', aabb_m=[[.4, .2, 0], [.6, .3, .1]])
    result = path([0, 0, .05], [1, 0, .05],
                  bounds=[[0, 0, 0], [0, .2, 0]], obstacles=[obstacle])
    assert result['decision'] == 'need_human_approve'


@pytest.mark.parametrize(('start', 'end'), [
    ([float('nan'), 0, 0], [1, 0, 0]), ([0, 0, 0], [float('inf'), 0, 0]),
    ([True, 0, 0], [1, 0, 0]), ([0, 0], [1, 0, 0]),
    ([1e308, 0, 0], [-1e308, 0, 0]),
])
def test_invalid_policy_path_arguments_reject(start, end):
    result = path(start, end)
    assert result['decision'] == 'reject'
    assert result['reason'] == 'invalid_path_arguments'


@pytest.mark.parametrize('changes', [
    {'moving_bounds': [[0, 0, 0], [float('nan'), 0, 0]]},
    {'moving_bounds': [[1, 0, 0], [0, 0, 0]]},
    {'forbidden_regions': [[[.5, .4], [0, .1]]]},
    {'forbidden_regions': [[[.4, .5], [float('nan'), .1]]]},
    {'obstacles': [dict(id='x', kind='other', aabb_m=POINT)]},
    {'obstacles': [dict(id='x', kind='protected', aabb_m=[[0, 0, 0], [1, 1]])]},
    {'path_covered': 'yes'},
])
def test_malformed_trusted_geometry_is_configuration_error(changes):
    arguments = dict(moving_bounds=POINT, forbidden_regions=[], obstacles=[], path_covered=True)
    arguments.update(changes)
    with pytest.raises(ValueError):
        check_path([0, 0, 0], [1, 1, 1], **arguments)


def test_late_invalid_configuration_cannot_hide_behind_an_early_intrusion():
    with pytest.raises(ValueError):
        path([0, 0, 0], [1, 1, 1], regions=[[[0, 1], [0, 1]]],
             obstacles=[dict(id='x', kind='protected', aabb_m='invalid')])


def test_checks_leave_all_inputs_unchanged():
    arguments = dict(moving_bounds=BLOCK, forbidden_regions=[[[.4, .5], [-.1, .1]]],
                     obstacles=[dict(id='x', kind='bottle', aabb_m=[[.2, 0, 0], [.3, .1, .2]])],
                     path_covered=True)
    before = deepcopy(arguments)
    check_path([.1, 0, .2], [.6, 0, .2], **arguments)
    assert arguments == before
