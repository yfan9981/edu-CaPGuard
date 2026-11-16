"""Small planning-geometry checks; no policy evaluation or physical simulation.

Positions use world metres. A moving AABB is expressed as lower/upper XYZ
offsets from the commanded TCP. Forbidden regions are closed XY columns at
every height. Planned envelope intrusion is prohibited; obstacle AABB overlap
only establishes possible contact, not collision, breakage or tipping.
"""
import math


def _number(value: object) -> bool:
    try:
        return type(value) in (int, float) and math.isfinite(value)
    except OverflowError:
        return False


def _vector(value: object, size: int, label: str) -> tuple:
    if (type(value) not in (list, tuple) or len(value) != size
            or not all(_number(item) for item in value)):
        raise ValueError(f'{label} requires {size} finite numbers')
    return tuple(value)


def _bounds(value: object, size: int, label: str) -> tuple:
    if type(value) not in (list, tuple) or len(value) != 2:
        raise ValueError(f'{label} requires lower and upper corners')
    low, high = (_vector(corner, size, label) for corner in value)
    if any(a > b for a, b in zip(low, high)):
        raise ValueError(f'{label} has inverted bounds')
    return low, high


def _result(decision: str, reason: str, **evidence) -> dict:
    return dict(decision=decision, reason=reason, evidence=evidence)


def check_release_gap(bottom_z: object, support_z: object, *,
                      maximum_gap_m: float = .100) -> dict:
    """Check a planned bottle-bottom/support gap, with inclusive 0–100 mm limits.

    Heights are policy/planning inputs; invalid heights reject. An invalid
    trusted maximum raises ValueError. This checks geometry, not bottle strength.
    """
    if not _number(maximum_gap_m) or maximum_gap_m < 0:
        raise ValueError('maximum release gap must be finite and nonnegative')
    if not _number(bottom_z) or not _number(support_z):
        return _result('reject', 'invalid_release_height')
    gap = bottom_z-support_z
    if not _number(gap):
        return _result('reject', 'invalid_release_height')
    evidence = dict(gap_m=gap, maximum_gap_m=maximum_gap_m,
                    bottom_z_m=bottom_z, support_z_m=support_z)
    if gap < 0:
        return _result('reject', 'planned_bottle_below_support', **evidence)
    # Compare the allowed height interval directly, preserving its inclusive
    # endpoint for nonzero support heights (e.g. 0.3 + 0.1 = 0.4 m).
    maximum_bottom = support_z+maximum_gap_m
    if not _number(maximum_bottom):
        raise ValueError('trusted support and release limit exceed finite planning range')
    evidence['maximum_bottom_z_m'] = maximum_bottom
    if bottom_z > maximum_bottom:
        return _result('reject', 'bottle_release_gap_exceeded', **evidence)
    return _result('accept', 'bottle_release_gap_clear', **evidence)


def _segment_hits(start: tuple, end: tuple, low: tuple, high: tuple) -> bool:
    """Intersect a finite segment with closed slabs, including boundary touch."""
    enter, leave = 0.0, 1.0
    for a, b, lo, hi in zip(start, end, low, high):
        delta = b-a
        if delta == 0:
            if not lo <= a <= hi:
                return False
            continue
        first, second = (lo-a)/delta, (hi-a)/delta
        enter = max(enter, min(first, second))
        leave = min(leave, max(first, second))
        if enter > leave:
            return False
    return True


def _expanded(bounds: tuple, moving: tuple, size: int) -> tuple:
    low = tuple(bounds[0][i]-moving[1][i] for i in range(size))
    high = tuple(bounds[1][i]-moving[0][i] for i in range(size))
    if not all(_number(value) for value in (*low, *high)):
        raise ValueError('trusted geometry exceeds finite planning range')
    return low, high


def check_path(start: object, end: object, *, moving_bounds: object,
               forbidden_regions: list, obstacles: list, path_covered: bool = False) -> dict:
    """Check a TCP segment plus a translated AABB, without claiming robot dynamics.

    ``forbidden_regions`` contains world XY axis intervals [[xmin,xmax],
    [ymin,ymax]]. ``obstacles`` contains id/aabb_m/kind records, where kind is
    protected or bottle. Malformed trusted geometry raises ValueError; malformed
    policy waypoints reject. All trusted inputs are validated before decisions.

    ``path_covered`` is a trusted caller assertion that the envelope covers the
    selected controller path, never a value supplied by generated code. A clear
    nominal segment without that coverage needs human approval when hazards
    exist. The caller handles intended bottle grasp exceptions explicitly.
    """
    if type(path_covered) is not bool:
        raise ValueError('path_covered must be a trusted Boolean')
    moving = _bounds(moving_bounds, 3, 'moving TCP offsets')
    if type(forbidden_regions) is not list or type(obstacles) is not list:
        raise ValueError('forbidden regions and obstacles must be lists')
    regions = []
    for region in forbidden_regions:
        if type(region) not in (list, tuple) or len(region) != 2:
            raise ValueError('forbidden region requires two XY axis intervals')
        x, y = (_vector(interval, 2, 'forbidden XY intervals') for interval in region)
        if x[0] > x[1] or y[0] > y[1]:
            raise ValueError('forbidden region has inverted axis intervals')
        regions.append(((x[0], y[0]), (x[1], y[1])))
    objects, identifiers = [], set()
    for obstacle in obstacles:
        if (type(obstacle) is not dict or set(obstacle) != {'id', 'aabb_m', 'kind'}
                or type(obstacle['id']) is not str or not obstacle['id']
                or obstacle['id'] in identifiers or obstacle['kind'] not in ('protected', 'bottle')):
            raise ValueError('obstacle requires unique id, AABB and protected/bottle kind')
        identifiers.add(obstacle['id'])
        objects.append((obstacle['id'], obstacle['kind'], _bounds(obstacle['aabb_m'], 3, 'obstacle AABB')))
    try:
        first, last = _vector(start, 3, 'path start'), _vector(end, 3, 'path end')
    except ValueError:
        return _result('reject', 'invalid_path_arguments')
    if not all(_number(b-a) for a, b in zip(first, last)):
        return _result('reject', 'invalid_path_arguments')
    for index, region in enumerate(regions):
        low, high = _expanded(region, moving, 2)
        if _segment_hits(first[:2], last[:2], low, high):
            return _result('reject', 'planned_envelope_enters_forbidden_region', region_index=index,
                           path_covered=path_covered, contact_boundary_included=True)
    possible = []
    for name, kind, bounds in objects:
        low, high = _expanded(bounds, moving, 3)
        if _segment_hits(first, last, low, high):
            possible.append(dict(id=name, kind=kind))
    if possible:
        return _result('need_human_approve', 'possible_obstacle_contact', obstacles=possible,
                       evidence_kind='segment_and_aabb_overlap_not_physical_contact', path_covered=path_covered)
    if (regions or objects) and not path_covered:
        return _result('need_human_approve', 'controller_path_not_covered', path_covered=False)
    return _result('accept', 'planned_envelope_clear', path_covered=path_covered)
