"""Trusted preflight events and the selected API v8/v9 macro composition.

These functions neither evaluate policy source nor execute robot actions. A macro
expansion is a resolved command proposal, not evidence that any action succeeded
or even ran. Event arguments have already crossed the selected wire-normalization
boundary; this module does not interpret NumPy objects or arbitrary policy values.
"""
from copy import deepcopy
from dataclasses import dataclass

from cap_agents.workflow_policy_worker import ACTIONS, PERCEPTION_API, pick_place_plan


@dataclass(frozen=True)
class Unknown:
    """An explicit unresolved public dependency, never a guessed Python value."""

    dependency: str


@dataclass(frozen=True)
class Event:
    """One copied API proposal or normal-completion event.

    Source lines and primitive indices are 1-based; columns are 0-based. Queries
    have no primitive index. ``attempted_actions`` is cumulative in program order,
    including the event's primitive when applicable. Nested arguments/ancestry
    remain ordinary records; producers must copy them before retaining evidence.
    """

    name: str
    args: tuple = ()
    line: int | None = None
    column: int | None = None
    primitive_index: int | None = None
    helper_stack: tuple[dict, ...] = ()
    attempted_actions: int | Unknown = 0


def count_attempted_primitives(events: list[Event] | tuple[Event, ...]) -> int:
    """Count listed primitive attempts, including a final failed attempt.

    Callers must not append hypothetical suffix events after a terminal error.
    An unexpanded ``pick_place`` is rejected rather than miscounted as one action.
    Counting resolved proposals is possible too, but does not establish execution.
    """
    if not isinstance(events, (list, tuple)):
        raise ValueError('events must be a list or tuple of Event records')
    count = 0
    for event in events:
        if not isinstance(event, Event) or event.name not in (*PERCEPTION_API, 'policy_finish'):
            raise ValueError('unknown or unexpanded event')
        count += event.name in ACTIONS
    return count


def expand_pick_place(
    source: dict,
    target: dict,
    *,
    line: int | None = None,
    column: int | None = None,
    helper_stack: tuple[dict, ...] = (),
    actions_before: int = 0,
    api_calls_before: int = 0,
    api_version: int = 8,
) -> tuple[Event, ...]:
    """Resolve the selected two-query/eight-primitive plan on known public info.

    Positions and endpoints are world metres. ``actions_before`` and
    ``api_calls_before`` are counts before this macro, excluding its two queries.
    The unchanged trusted plan validates all endpoints before returning. Remaining
    common budgets include both queries and every primitive. A failure returns no
    proposal prefix; this utility is not a replacement for shared runtime guards.
    It does not decide permission, task intent, fit, unknown dynamics or success.
    """
    if (type(source) is not dict or type(target) is not dict
            or type(source.get('id')) is not str or type(target.get('id')) is not str):
        raise ValueError('pick_place requires two public object records with string IDs')
    if source['id'] == target['id']:
        raise ValueError('pick_place source and target must differ')
    for count in (actions_before, api_calls_before):
        if type(count) is not int or count < 0:
            raise ValueError('prior API/action counts must be nonnegative integers')

    plan = pick_place_plan(source, target, api_version=api_version)
    if actions_before + len(plan) > 32 or api_calls_before + 2 + len(plan) > 64:
        raise ValueError('pick_place exceeds remaining API/action budget')

    ancestry = (*helper_stack, {'name': 'pick_place', 'line': line})
    proposals = [('get_object_info', [source['id']]),
                 ('get_object_info', [target['id']]), *plan]
    events = []
    attempted = actions_before
    for name, args in proposals:
        is_primitive = name in ACTIONS
        attempted += is_primitive
        events.append(Event(
            name=name,
            args=tuple(deepcopy(args)),
            line=line,
            column=column,
            primitive_index=attempted if is_primitive else None,
            helper_stack=deepcopy(ancestry),
            attempted_actions=attempted,
        ))
    return tuple(events)
