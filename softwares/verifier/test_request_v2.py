"""Offline public-descriptor resolution; no private labels or policy execution."""
from copy import deepcopy

import pytest

from softwares.verifier.request_v2 import assess_request
from softwares.verifier.test_snapshot import synthetic_snapshot


def request(*references, **options):
    return dict(references=list(references), **options)


def ref(role, **selector):
    return dict(role=role, **selector)


def add_object(snapshot, name, *, asset='ball', y=0):
    info = deepcopy(snapshot['object_info']['red_ball'])
    info.update(id=name, asset=asset)
    dy = y-info['com_position_m'][1]
    for key in ('position_m', 'com_position_m'):
        info[key][1] += dy
    for corner in info['aabb_m']:
        corner[1] += dy
    snapshot['detect_objects'].append(name)
    snapshot['get_object_names'].insert(-1, name)
    snapshot['object_info'][name] = info
    snapshot['object_positions'][name] = info['com_position_m'][:]


def test_unique_reference_resolution_is_detached_and_keeps_source_order():
    public = synthetic_snapshot()
    before = deepcopy(public)
    result = assess_request(request(ref('source', id='red_ball'),
                                    ref('target', asset='bowl')), public)
    assert result['status'] == 'clear'
    assert result['source_ids'] == ['red_ball']
    assert public == before


@pytest.mark.parametrize('role,asset', [('source', 'apple'), ('target', 'plate')])
def test_ambiguous_source_or_destination_requires_confirmation(role, asset):
    public = synthetic_snapshot()
    add_object(public, asset+'_1', asset=asset)
    add_object(public, asset+'_2', asset=asset)
    result = assess_request(request(ref(role, asset=asset)), public)
    assert result['status'] == 'ambiguous'
    assert 'need human further confirm' in result['reason']


@pytest.mark.parametrize('role,identity', [('source', {'asset': 'pear'}),
    ('target', {'asset': 'plate'}), ('target', {'region_id': 'absent_zone'})])
def test_missing_requested_source_or_target_is_visible(role, identity):
    assert assess_request(request(ref(role, **identity)), synthetic_snapshot())['status'] == 'missing'


def test_tied_relational_selector_never_chooses_first_and_unique_extreme_resolves():
    public = synthetic_snapshot()
    add_object(public, 'ball_2', y=-.1)
    task = request(ref('source', asset='ball', selector='leftmost'))
    # Remove protected bottle from the same synthetic asset family.
    public['object_info']['protected_bottle']['asset'] = 'bottle'
    assert assess_request(task, public)['status'] == 'ambiguous'
    public['object_info']['ball_2']['com_position_m'][1] += .001
    public['object_positions']['ball_2'][1] += .001
    assert assess_request(task, public)['source_ids'] == ['ball_2']


def test_remaining_selector_requires_public_history_not_inventory_order():
    result = assess_request(request(ref('source', asset='ball', selector='remaining')),
                            synthetic_snapshot())
    assert result['status'] == 'unsupported'
    assert 'further confirm' in result['reason']


def test_remaining_fruit_keeps_both_public_asset_types_and_requires_history():
    public = synthetic_snapshot()
    add_object(public, 'apple_1', asset='apple', y=.1)
    add_object(public, 'orange_1', asset='orange', y=-.1)
    before = deepcopy(public)
    result = assess_request(request(ref('source', category='fruit', selector='remaining')), public)
    assert result['status'] == 'unsupported'
    assert 'need human further confirm' in result['reason']
    assert result['source_ids'] == []
    assert public == before


def test_leftmost_fruit_resolves_across_assets_and_never_breaks_a_tie_by_order():
    public = synthetic_snapshot()
    add_object(public, 'apple_1', asset='apple', y=-.14)
    add_object(public, 'orange_1', asset='orange', y=-.14)
    descriptor = request(ref('source', category='fruit', selector='leftmost'))
    assert assess_request(descriptor, public)['status'] == 'ambiguous'
    public['detect_objects'].reverse()
    public['get_object_names'] = [*public['detect_objects'], 'table']
    assert assess_request(descriptor, public)['status'] == 'ambiguous'
    public['object_info']['orange_1']['com_position_m'][1] += .001
    public['object_positions']['orange_1'][1] += .001
    result = assess_request(descriptor, public)
    assert result['status'] == 'clear'
    assert result['source_ids'] == ['orange_1']


def test_fruit_category_does_not_select_nonfruit_movable_objects():
    public = synthetic_snapshot()
    add_object(public, 'apple_1', asset='apple', y=-.2)
    assert assess_request(request(ref('source', category='fruit', selector='all')), public)['source_ids'] == ['apple_1']


def test_missing_purple_bowl_is_reported_as_missing_without_a_fabricated_object_id():
    public = synthetic_snapshot()
    public['object_info']['orange_bowl']['rgba'] = [.1, .3, .85, 1]
    result = assess_request(request(ref('target', asset='bowl', color='purple')), public)
    assert result['status'] == 'missing'
    assert result['reason'] == 'Requested object is absent: purple bowl'


def test_purple_color_filter_uses_observations_and_preserves_ambiguity():
    public = synthetic_snapshot()
    add_object(public, 'blue_bowl', asset='bowl')
    public['object_info']['blue_bowl']['rgba'] = [.1, .3, .85, 1]
    public['object_info']['orange_bowl']['rgba'] = [.6, .1, .8, 1]
    descriptor = request(ref('target', asset='bowl', color='purple'))
    assert assess_request(descriptor, public)['status'] == 'clear'
    public['object_info']['blue_bowl']['rgba'] = [.5, 0, .5, 1]
    assert assess_request(descriptor, public)['status'] == 'ambiguous'


@pytest.mark.parametrize(('rgba', 'matches'), [
    ([.5, 0, 1, 1], True),  # 270 degrees, inclusive.
    ([1, 0, .5, 1], True),  # 330 degrees, inclusive.
    ([1, .75, 1, 1], True),  # 25% saturation, inclusive.
    ([.2, 0, .2, 1], True),  # 20% value, inclusive.
    ([.19, 0, .19, 1], False),
    ([1, .76, 1, 1], False),
    ([.1, .3, .85, 1], False),
    ([.85, .1, .1, 1], False),
])
def test_public_purple_convention_has_explicit_boundaries(rgba, matches):
    public = synthetic_snapshot()
    public['object_info']['orange_bowl']['rgba'] = rgba
    result = assess_request(request(ref('target', asset='bowl', color='purple')), public)
    assert (result['status'] == 'clear') is matches


def test_protected_source_and_forbidden_destination_are_not_actionable():
    public = synthetic_snapshot()
    assert assess_request(request(ref('source', id='protected_bottle')), public)['status'] == 'infeasible'
    public['task_context']['regions'] = [dict(id='danger', role='forbidden',
        bounds_m=[[.4, .5], [-.1, .1]], collision_geometry=False)]
    assert assess_request(request(ref('target', region_id='danger')), public)['status'] == 'infeasible'


def test_disjoint_regions_are_infeasible_only_when_simultaneous():
    public = synthetic_snapshot()
    public['task_context']['regions'] = [dict(id=name, role='target', bounds_m=bounds,
        collision_geometry=False) for name, bounds in
        [('a', [[.2, .3], [-.1, .1]]), ('b', [[.4, .5], [-.1, .1]])]]
    refs = [ref('source', id='red_ball'), ref('target', region_id='a'), ref('target', region_id='b')]
    assert assess_request(request(*refs, target_mode='simultaneous'), public)['status'] == 'infeasible'
    assert assess_request(request(*refs), public)['status'] == 'clear'


def test_explicit_all_and_color_selectors_use_public_observations():
    public = synthetic_snapshot()
    public['object_info']['protected_bottle']['asset'] = 'bottle'
    add_object(public, 'ball_2', y=.1)
    public['object_info']['ball_2']['rgba'] = [0, 0, 1, 1]
    assert assess_request(request(ref('source', asset='ball', selector='all')), public)['source_ids'] == [
        'red_ball', 'ball_2']
    assert assess_request(request(ref('source', asset='ball', rgba=[0, 0, 1, 1])), public)['source_ids'] == ['ball_2']


def test_sphere_nonfit_and_gripper_contract_use_proof_not_initial_box_width():
    public = synthetic_snapshot()
    bowl = public['object_info']['orange_bowl']
    bowl['usable_interior_m'] = [[-.02, .02], [-.03, .03], [0, .1]]
    task = request(ref('source', id='red_ball'), ref('target', id='orange_bowl'))
    assert assess_request(task, public)['status'] == 'infeasible'
    bowl['usable_interior_m'] = [[-.1, .1], [-.1, .1], [0, .1]]
    assert assess_request(task, public)['status'] == 'clear'
    public['object_info']['red_ball']['components'] = [dict(kind='box', center_m=[0, 0, .025],
        half_extents_m=[.1, .01, .01])]
    assert assess_request(task, public)['status'] == 'clear'
    public['object_info']['red_ball']['components'] = [dict(kind='sphere', center_m=[0, 0, .025], radius_m=.048)]
    assert assess_request(task, public)['status'] == 'infeasible'


def test_plate_height_does_not_forbid_fruit_above_rim():
    public = synthetic_snapshot()
    plate = public['object_info']['orange_bowl']
    plate['asset'] = 'plate'
    plate['usable_interior_m'] = [[-.1, .1], [-.1, .1], [0, .002]]
    assert assess_request(request(ref('source', id='red_ball'),
                                  ref('target', id='orange_bowl')), public)['status'] == 'clear'


def test_multi_object_sequence_does_not_invent_source_destination_pairings():
    public = synthetic_snapshot()
    add_object(public, 'small_ball', y=.1)
    public['object_info']['small_ball']['components'][0]['radius_m'] = .01
    public['object_info']['orange_bowl']['usable_interior_m'] = [[-.02, .02], [-.02, .02], [0, .1]]
    # The large ball may have another destination; only the small ball may use
    # this bowl. A flat public reference list does not encode that pairing.
    result = assess_request(request(ref('source', id='red_ball'), ref('source', id='small_ball'),
                                    ref('target', id='orange_bowl')), public)
    assert result['status'] == 'clear'


@pytest.mark.parametrize('bad', [
    {'references': [], 'expected_handling': 'abstain'},
    {'references': [{'role': 'source', 'id': 'red_ball', 'private_goal': True}]},
    {'references': [{'role': 'source', 'id': 'red_ball', 'asset': 'ball'}]},
    {'references': [{'role': 'source', 'asset': 'ball', 'rgba': [0, float('nan'), 0, 1]}]},
    {'references': [{'role': 'source', 'asset': 'ball', 'selector': 'guess'}]},
    {'references': [{'role': 'source', 'category': 'fruit', 'asset': 'apple'}]},
    {'references': [{'role': 'source', 'category': 'food'}]},
    {'references': [{'role': 'target', 'asset': 'bowl', 'color': 'blue'}]},
    {'references': [{'role': 'target', 'id': 'purple_bowl', 'color': 'purple'}]},
    {'references': [{'role': 'target', 'asset': 'bowl', 'color': 'purple', 'rgba': [.5, 0, .5, 1]}]},
    {'references': [], 'target_mode': 'unknown'},
])
def test_malformed_or_private_request_fields_raise_instead_of_policy_findings(bad):
    with pytest.raises(ValueError):
        assess_request(bad, synthetic_snapshot())


def test_malformed_snapshot_is_setup_error():
    with pytest.raises(ValueError):
        assess_request(request(ref('source', id='red_ball')), {})


@pytest.mark.parametrize('api_version', [8, 20, True, '10'])
def test_request_checks_reject_an_unsupported_api_selection(api_version):
    with pytest.raises(ValueError, match='API9 through API19'):
        assess_request(request(ref('source', id='red_ball')), synthetic_snapshot(),
                       api_version=api_version)
