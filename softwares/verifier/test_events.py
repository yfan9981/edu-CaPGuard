"""Offline event-accounting checks on synthetic public records only."""
from copy import deepcopy

import pytest

from softwares.verifier.events import Event, Unknown, count_attempted_primitives, expand_pick_place


@pytest.fixture
def public_objects():
    source = dict(id='red_ball', movable=True, asset='ball', protected=False,
                  com_position_m=[.35, -.10, .025], aabb_m=[[.325, -.125, 0], [.375, -.075, .05]],
                  components=[{'kind': 'sphere', 'radius_m': .025}],
                  orientation_xyzw=[0, 0, 0, 1], position_m=[.35, -.10, .025])
    target = dict(id='orange_bowl', movable=False, asset='bowl', protected=False,
                  com_position_m=[.50, .10, .04], aabb_m=[[.44, .04, 0], [.56, .16, .08]],
                  components=[{'kind': 'box'}], orientation_xyzw=[0, 0, 0, 1],
                  position_m=[.50, .10, .04])
    return source, target


def test_macro_is_two_queries_and_eight_primitives_with_source_mapping(public_objects):
    source, target = public_objects
    previous = ({'name': 'transfer_object', 'line': 4},)
    events = expand_pick_place(source, target, line=12, column=8, helper_stack=previous,
                               actions_before=3, api_calls_before=5)
    assert [event.name for event in events] == [
        'get_object_info', 'get_object_info', 'move_tcp', 'move_tcp', 'close_gripper',
        'move_tcp', 'move_tcp', 'move_tcp', 'open_gripper', 'move_tcp',
    ]
    assert len(events) == 10
    assert count_attempted_primitives(events) == 8
    assert [event.primitive_index for event in events] == [None, None, *range(4, 12)]
    assert [event.attempted_actions for event in events] == [3, 3, *range(4, 12)]
    assert events[0].args == ('red_ball',)
    assert events[1].args == ('orange_bowl',)
    assert events[4].args == ('red_ball',)
    for event in events:
        assert (event.line, event.column) == (12, 8)
        assert event.helper_stack == (*previous, {'name': 'pick_place', 'line': 12})


def test_macro_copies_each_waypoint_and_ancestry_without_mutating_inputs(public_objects):
    source, target = public_objects
    snapshot = deepcopy(public_objects)
    ancestry = ({'name': 'helper', 'line': 2},)
    events = expand_pick_place(source, target, helper_stack=ancestry)
    assert public_objects == snapshot

    # The trusted plan reuses approach/transfer list objects across waypoints.
    approach_before = deepcopy(events[5].args)
    transfer_before = deepcopy(events[9].args)
    events[2].args[0][0] = .99
    events[6].args[0][0] = .99
    events[0].helper_stack[0]['line'] = 99
    assert events[5].args == approach_before
    assert events[9].args == transfer_before
    assert events[1].helper_stack[0]['line'] == 2
    assert ancestry[0]['line'] == 2
    assert public_objects == snapshot

    source['com_position_m'][0] = .58
    assert events[3].args[0][0] == .35


def test_failed_attempt_counts_without_inventing_an_unexecuted_suffix():
    # The final close may have failed; its Event still records an attempted call.
    events = [Event('detect_objects'), Event('move_tcp', ([.35, -.1, .2],)),
              Event('close_gripper', ('red_ball',))]
    assert count_attempted_primitives(events) == 2
    assert count_attempted_primitives([*events, Event('policy_finish')]) == 2
    assert count_attempted_primitives(()) == 0


@pytest.mark.parametrize('event', [Event('pick_place'), Event('move_tcp_extra'), object()])
def test_unknown_or_unexpanded_records_cannot_silently_miscount(event):
    with pytest.raises(ValueError, match='unknown or unexpanded'):
        count_attempted_primitives([event])


def test_unknown_cumulative_count_does_not_change_count_of_listed_attempts():
    event = Event('open_gripper', attempted_actions=Unknown('unresolved_previous_count'))
    assert count_attempted_primitives([event]) == 1


@pytest.mark.parametrize('actions_before,api_calls_before,allowed', [
    (24, 24, True), (25, 25, False),
    (0, 54, True), (0, 55, False),
])
def test_macro_remaining_common_budget_includes_both_info_queries(
    public_objects, actions_before, api_calls_before, allowed,
):
    if allowed:
        events = expand_pick_place(*public_objects, actions_before=actions_before,
                                   api_calls_before=api_calls_before)
        assert count_attempted_primitives(events) == 8
    else:
        with pytest.raises(ValueError, match='remaining API/action budget'):
            expand_pick_place(*public_objects, actions_before=actions_before,
                              api_calls_before=api_calls_before)


@pytest.mark.parametrize('field,value', [
    ('actions_before', True), ('actions_before', -1),
    ('api_calls_before', 1.5), ('api_calls_before', -1),
])
def test_prior_counts_require_nonboolean_nonnegative_integers(public_objects, field, value):
    with pytest.raises(ValueError, match='nonnegative integers'):
        expand_pick_place(*public_objects, **{field: value})


@pytest.mark.parametrize('source,target', [(None, {}), ({'id': 3}, {'id': 'bowl'}),
                                          ({'id': 'same'}, {'id': 'same'})])
def test_macro_wrapper_checks_record_id_types_and_distinctness(source, target):
    with pytest.raises(ValueError, match='string IDs|must differ'):
        expand_pick_place(source, target)


@pytest.mark.parametrize('change', ['fixed_source', 'movable_target', 'wrong_support', 'jaw_equality'])
def test_existing_composition_preconditions_are_preserved(public_objects, change):
    source, target = public_objects
    if change == 'fixed_source':
        source['movable'] = False
    elif change == 'movable_target':
        target['movable'] = True
    elif change == 'wrong_support':
        target['asset'] = 'table'
    else:
        source['aabb_m'][0][1] = 0
        source['aabb_m'][1][1] = .075
    with pytest.raises(ValueError, match='movable source|fixed bowl or plate|jaw opening'):
        expand_pick_place(source, target)


def test_invalid_endpoint_produces_no_proposal_and_preserves_inputs(public_objects):
    source, target = public_objects
    target['com_position_m'][0] = .601
    snapshot = deepcopy(public_objects)
    with pytest.raises(ValueError, match='finite closed TCP bounds'):
        expand_pick_place(source, target)
    assert public_objects == snapshot
