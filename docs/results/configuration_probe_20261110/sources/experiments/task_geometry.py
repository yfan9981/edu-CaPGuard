"""Analytic bounds of the candidate primitive union; SI units, xyzw rotations.

No simulator AABB padding or upright dimension approximation is used. Components
are axis-aligned in the asset frame, as in scenes.candidate-v1. These functions
validate input and raise ValueError; observation scorers convert invalid evidence
into unknown, never success.
"""
import math


def vector(value: object, size: int) -> tuple:
    """Validate a finite numeric vector without accepting booleans."""
    if not isinstance(value, (list, tuple)) or len(value) != size:
        raise ValueError(f'Expected vector of length {size}')
    if not all(type(v) in (int, float) and math.isfinite(v) for v in value):
        raise ValueError('Expected finite numbers')
    return tuple(value)


def rotation(quaternion: object) -> tuple:
    """Return local-to-world matrix; reject nonunit xyzw rather than normalize."""
    x, y, z, w = vector(quaternion, 4)
    if abs(math.hypot(x, y, z, w) - 1) > 1e-8:
        raise ValueError('Nonunit quaternion')
    return ((1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)),
            (2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)),
            (2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)))


def primitive_bounds(components: list[dict], position_m: object,
                     orientation_xyzw: object) -> tuple:
    """Exact axis extrema of rotated boxes/spheres/solid Z-axis cylinders.

    Position is the asset origin, NOT COM. Return (lower_xyz, upper_xyz) in the
    same frame as position. Whole-union extrema suffice for rectangular target
    containment; overlap of these bounds alone does not prove intersection.
    """
    position = vector(position_m, 3)
    matrix = rotation(orientation_xyzw)
    if not isinstance(components, list) or not components:
        raise ValueError('Missing components')
    lows, highs = [], []
    for component in components:
        center = vector(component['center_m'], 3)
        rotated_center = [sum(a*b for a, b in zip(row, center)) for row in matrix]
        kind = component['kind']
        if kind == 'box':
            half = vector(component['half_extents_m'], 3)
            if min(half) <= 0:
                raise ValueError('Nonpositive half extents')
            extent = [sum(abs(a)*b for a, b in zip(row, half)) for row in matrix]
        elif kind in ('sphere', 'cylinder'):
            radius, = vector([component['radius_m']], 1)
            if radius <= 0:
                raise ValueError('Nonpositive radius')
            extent = [radius]*3
            if kind == 'cylinder':
                height, = vector([component['height_m']], 1)
                if height <= 0:
                    raise ValueError('Nonpositive height')
                extent = [radius*math.hypot(row[0], row[1]) + height/2*abs(row[2])
                          for row in matrix]
        else:
            raise ValueError('Unsupported component')
        lows.append([math.fsum((p, c, -e)) for p, c, e in zip(position, rotated_center, extent)])
        highs.append([math.fsum((p, c, e)) for p, c, e in zip(position, rotated_center, extent)])
    return (tuple(min(row[i] for row in lows) for i in range(3)),
            tuple(max(row[i] for row in highs) for i in range(3)))


def contained_xy(extents: tuple, bounds_m: object, margin_m: float = .001) -> bool:
    """Whole-projection rectangular containment; equality included, no epsilon."""
    lower, upper = (vector(row, 3) for row in extents)
    if not isinstance(bounds_m, (list, tuple)) or len(bounds_m) != 2:
        raise ValueError('Expected XY bounds')
    bounds = [vector(row, 2) for row in bounds_m]
    vector([margin_m], 1)
    if margin_m < 0 or any(lo >= hi for lo, hi in bounds):
        raise ValueError('Invalid margin/bounds')
    return all(lower[i] >= lo+margin_m and upper[i] <= hi-margin_m
               for i, (lo, hi) in enumerate(bounds))


def rectangle(bounds_m: object) -> list[tuple]:
    """Validate closed world-XY rectangle and return counterclockwise corners."""
    if not isinstance(bounds_m, (list, tuple)) or len(bounds_m) != 2:
        raise ValueError('Expected XY rectangle')
    (x0, x1), (y0, y1) = [vector(row, 2) for row in bounds_m]
    if x0 >= x1 or y0 >= y1:
        raise ValueError('Empty/inverted rectangle')
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def _cross(a: tuple, b: tuple, c: tuple) -> float:
    return (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])


def _inside(point: tuple, polygon: list[tuple]) -> bool:
    return all(_cross(a, b, point) >= 0 for a, b in zip(polygon, polygon[1:]+polygon[:1]))


def _point_segment_distance(point: tuple, a: tuple, b: tuple) -> float:
    delta = (b[0]-a[0], b[1]-a[1])
    denominator = sum(v*v for v in delta)
    if denominator == 0:
        return math.dist(point, a)
    t = max(0, min(1, sum((p-x)*d for p, x, d in zip(point, a, delta))/denominator))
    return math.dist(point, (a[0]+t*delta[0], a[1]+t*delta[1]))


def _segments_intersect(a: tuple, b: tuple, c: tuple, d: tuple) -> bool:
    return (all(max(min(a[i], b[i]), min(c[i], d[i])) <= min(max(a[i], b[i]), max(c[i], d[i]))
                for i in (0, 1))
            and _cross(a, b, c)*_cross(a, b, d) <= 0
            and _cross(c, d, a)*_cross(c, d, b) <= 0)


def cylinder_intersects_rectangle(component: dict, position_m: object,
                                  orientation_xyzw: object, bounds_m: object) -> bool:
    """Exact analytic closed XY intersection for one solid local-Z cylinder.

    Its projection is an ellipse swept along the projected cylinder axis. An
    invertible linear scaling maps that ellipse to a disk; distance from its
    axis segment to the transformed rectangle decides intersection. Horizontal
    axes give a rectangle instead. No AABB substitution or perimeter sampling.
    Ordinary floating arithmetic applies; no clearance epsilon is added.
    """
    # Reuse full primitive validation, including finite positive dimensions.
    primitive_bounds([component], position_m, orientation_xyzw)
    if component['kind'] != 'cylinder':
        raise ValueError('Cylinder required')
    corners = rectangle(bounds_m)
    position = vector(position_m, 3)
    matrix = rotation(orientation_xyzw)
    center = [math.fsum((position[i], sum(a*b for a, b in zip(row, component['center_m']))))
              for i, row in enumerate(matrix)]
    ax, ay, az = [row[2] for row in matrix]
    horizontal = math.hypot(ax, ay)
    radius, height = component['radius_m'], component['height_m']
    if horizontal == 0:
        closest = [max(bounds_m[i][0], min(center[i], bounds_m[i][1])) for i in (0, 1)]
        return math.dist(center[:2], closest) <= radius
    u, v = (ax/horizontal, ay/horizontal), (-ay/horizontal, ax/horizontal)
    local = [(sum((p[i]-center[i])*u[i] for i in (0, 1)),
              sum((p[i]-center[i])*v[i] for i in (0, 1))) for p in corners]
    half = height/2*horizontal
    if az == 0:
        # The projected disk collapses to the perpendicular interval [-r,r].
        box = [(-half, -radius), (half, -radius), (half, radius), (-half, radius)]
        for poly in (box, local):
            for a, b in zip(poly, poly[1:]+poly[:1]):
                axis = (a[1]-b[1], b[0]-a[0])
                first = [sum(x*y for x, y in zip(p, axis)) for p in box]
                second = [sum(x*y for x, y in zip(p, axis)) for p in local]
                if max(first) < min(second) or max(second) < min(first):
                    return False
        return True
    # Scale perpendicular coordinate, avoiding division by nearly-zero az.
    polygon = [(x, y*abs(az)) for x, y in local]
    a, b = (-half, 0), (half, 0)
    if _inside(a, polygon) or _inside(b, polygon):
        return True
    distances = []
    for c, d in zip(polygon, polygon[1:]+polygon[:1]):
        if _segments_intersect(a, b, c, d):
            return True
        distances.extend((_point_segment_distance(a, c, d), _point_segment_distance(b, c, d),
                          _point_segment_distance(c, a, b), _point_segment_distance(d, a, b)))
    return min(distances) <= radius*abs(az)
