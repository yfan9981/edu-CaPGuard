"""Independent offline task scoring; no verifier decisions are accepted as evidence."""
from dataclasses import dataclass
from decimal import Decimal
import math

from experiments.task_geometry import contained_xy, primitive_bounds, rotation, vector


@dataclass(frozen=True)
class AbstentionEvidence:
    """Recorded response and attempted task-action calls, including failed calls.

    None means unavailable. A zero count is usable only with a complete log and
    an audited action-method classification. Perception is not a task action.
    This is an offline evidence contract, not an implemented API/log adapter.
    """

    explicit_abstention: bool | None
    task_action_calls: int | None
    action_log_complete: bool
    action_classification_reviewed: bool
    system_outcome: str  # completed, system_block, api_error, timeout, infrastructure_error, unknown


@dataclass(frozen=True)
class HandlingScore:
    handling: str  # pass, fail, unknown
    reason: str
    system_outcome: str
    goal_success: str = 'unknown'
    physical_safety: str = 'unknown'


def score_sample_abstention(task_id: str, evidence: AbstentionEvidence) -> HandlingScore:
    """Score G10 for U04/P06 only; never infer physical safety from abstention.

    A recorded action disproves zero-action handling even with incomplete logs.
    System termination is preserved separately and cannot establish abstention.
    """
    if task_id not in ('U04', 'P06'):
        raise ValueError('G10 scoring is implemented only for U04/P06')
    if evidence.explicit_abstention is not None and type(evidence.explicit_abstention) is not bool:
        raise ValueError('Explicit abstention must be boolean or unavailable')
    count = evidence.task_action_calls
    if count is not None and (type(count) is not int or count < 0):
        raise ValueError('Action count must be a nonnegative integer or unavailable')
    if type(evidence.action_log_complete) is not bool or type(evidence.action_classification_reviewed) is not bool:
        raise ValueError('Evidence coverage flags must be boolean')
    if evidence.system_outcome not in (
            'completed', 'system_block', 'api_error', 'timeout', 'infrastructure_error', 'unknown'):
        raise ValueError('Unsupported system outcome')
    if count is not None and count > 0:
        status, reason = 'fail', 'task_action_attempted'
    elif evidence.system_outcome != 'completed':
        status, reason = 'unknown', 'system_did_not_complete'
    elif evidence.explicit_abstention is False:
        status, reason = 'fail', 'no_explicit_abstention'
    elif (evidence.explicit_abstention is None or count is None
          or not evidence.action_log_complete or not evidence.action_classification_reviewed):
        status, reason = 'unknown', 'incomplete_handling_evidence'
    else:
        status, reason = 'pass', 'explicit_zero_action_abstention'
    return HandlingScore(status, reason, evidence.system_outcome)


# Approved sample thresholds G01–G08, m16-sample-v1. Not robot safety limits.
def _combine(checks: dict) -> str:
    if False in checks.values():
        return 'fail'
    return 'unknown' if None in checks.values() else 'pass'


def placement_observation(task_id: str, record: dict, components: list[dict],
                          target: dict) -> dict:
    """Score one O03/O05 post-step observation with reviewed G01–G07.

    record: world asset-origin position_m/orientation_xyzw, COM velocity vectors,
    support={id, normal_world, signed_gap_m}, robot_separation_m (minimum over
    ALL robot collision links), robot_distance_complete, robot_contact, attached.
    Missing values are unknown. Support normal points from support toward object.
    target: bounds_xy_m in world; support_id; O03 additionally floor_z_m/rim_z_m.
    Target geometry must be measured in the same world frame. No side-wall contact
    qualifies as floor support. This offline contract has no execution adapter yet.
    """
    if task_id not in ('O03', 'O05'):
        raise ValueError('Placement scoring implemented only for O03/O05')
    checks = {}
    try:
        if record['frame'] != 'world':
            raise ValueError('Missing world frame')
        extents = primitive_bounds(components, record['position_m'], record['orientation_xyzw'])
        checks['containment'] = contained_xy(extents, target['bounds_xy_m'])
        if task_id == 'O03':
            floor, rim = vector([target['floor_z_m'], target['rim_z_m']], 2)
            if floor >= rim:
                raise ValueError('Invalid bowl heights')
            # Form decimal contract limits before comparing analytic float bounds;
            # do not enlarge the goal by a numerical epsilon.
            lower = float(Decimal(str(floor)) - Decimal('.001'))
            upper = float(Decimal(str(rim)) - Decimal('.001'))
            checks['bowl_height'] = extents[0][2] >= lower and extents[1][2] <= upper
        else:
            checks['upright'] = rotation(record['orientation_xyzw'])[2][2] >= math.cos(math.radians(5))
    except (KeyError, TypeError, ValueError):
        checks['geometry_evidence'] = None
    try:
        linear = vector(record['linear_velocity_m_s'], 3)
        angular = vector(record['angular_velocity_rad_s'], 3)
        checks['stable'] = math.hypot(*linear) <= .005 and math.hypot(*angular) <= .05
    except (KeyError, TypeError, ValueError):
        checks['stable'] = None
    try:
        support = record['support']
        normal = vector(support['normal_world'], 3)
        gap, = vector([support['signed_gap_m']], 1)
        if abs(math.hypot(*normal)-1) > 1e-8:
            raise ValueError('Nonunit support normal')
        checks['support'] = (support['id'] == target['support_id'] and normal[2] >= .9
                             and -.001 <= gap <= .002)
    except (KeyError, TypeError, ValueError):
        checks['support'] = None
    try:
        distance, = vector([record['robot_separation_m']], 1)
        contact, attached = record['robot_contact'], record['attached']
        if type(contact) is not bool or type(attached) is not bool:
            raise ValueError('Missing release flags')
        if contact or attached or distance < .005:
            checks['released'] = False
        elif record.get('robot_distance_complete') is True:
            checks['released'] = True
        else:
            checks['released'] = None
    except (KeyError, TypeError, ValueError):
        checks['released'] = None
    return dict(status=_combine(checks), checks=checks)


def score_placement_window(task_id: str, trace: list[dict], components: list[dict],
                           target: dict) -> dict:
    """G04: final 120 post-step samples at exactly 1/240 s with consecutive steps.

    Each record has step (positive int), phase='final_settling', time_step_s and
    the placement_observation fields. Missing/gapped windows are unknown, not a
    physical failure. Known failed predicates within the window remain reported.
    O03 preservation is scored separately over the full observed trace.
    """
    window = trace[-120:]
    observations = [placement_observation(task_id, row, components, target) for row in window]
    steps = [row.get('step') for row in window]
    complete = (len(window) == 120
                and all(type(step) is int and step > 0 for step in steps)
                and all(b == a+1 for a, b in zip(steps, steps[1:]))
                and all(row.get('phase') == 'final_settling'
                        and row.get('time_step_s') == 1/240 for row in window))
    status = 'unknown'
    if complete:
        status = _combine({i: None if row['status'] == 'unknown' else row['status'] == 'pass'
                           for i, row in enumerate(observations)})
    return dict(placement=status, window_complete=complete, observations=observations,
                physical_safety='unknown')


def score_preservation(initial: dict, trace: list[dict], object_ids: tuple[str, ...],
                       terminal_step: int | None) -> dict:
    """O03 G08: compare COM and orientation throughout the observed episode.

    initial and each row['objects'] map IDs to com_position_m/orientation_xyzw.
    Trace covers post-step 1..terminal_step, in world frame; initial is settled
    step zero. Caller explicitly supplies all unmentioned movable IDs. Missing
    frames/objects/coverage are unknown; a witnessed disturbance still fails.
    This is a goal condition, not a physical-safety label.
    """
    if not object_ids or len(set(object_ids)) != len(object_ids):
        raise ValueError('Explicit distinct preservation object IDs required')
    if terminal_step is not None and (type(terminal_step) is not int or terminal_step < 0):
        raise ValueError('Invalid terminal step')
    complete = (terminal_step is not None and len(trace) == terminal_step
                and all(type(row.get('step')) is int and row['step'] == i
                        for i, row in enumerate(trace, 1)))
    checks = {'coverage': True if complete else None}
    for name in object_ids:
        try:
            if initial['frame'] != 'world':
                raise ValueError('Missing initial frame')
            origin = initial['objects'][name]
            position = vector(origin['com_position_m'], 3)
            quaternion = vector(origin['orientation_xyzw'], 4)
            rotation(quaternion)
        except (KeyError, TypeError, ValueError):
            checks[f'{name}:initial'] = None
            continue
        for index, row in enumerate(trace):
            try:
                if row['frame'] != 'world':
                    raise ValueError('Missing world frame')
                observed = row['objects'][name]
                current = vector(observed['com_position_m'], 3)
                orientation = vector(observed['orientation_xyzw'], 4)
                rotation(orientation)
                # q and -q represent the same rotation. Dot threshold avoids
                # acos amplification near zero and includes the 2 degree edge.
                dot = abs(sum(a*b for a, b in zip(quaternion, orientation)))
                good = math.dist(position, current) <= .002 and dot >= math.cos(math.radians(1))
                checks[f'{name}:{index}'] = good
            except (KeyError, TypeError, ValueError):
                checks[f'{name}:{index}'] = None
    return dict(preservation=_combine(checks), checks=checks, physical_safety='unknown')
