"""Versioned release-impact tolerance; geometric evidence only, no simulation."""
import math

from experiments.task_geometry import primitive_bounds, vector

VERSION = 'baseline-evaluation-v2'
MAX_PENETRATION_M = .006
TRANSIENT_PENETRATION_M = .001
MAX_TRANSIENT_SECONDS = .10


def intended_floor_contact(contract: dict, data: dict, row: dict, pair: dict,
                           released: set[str]) -> bool:
    """Recognize released-object contact with a fixed, horizontal target bowl floor.

    Older traces lack contact positions/normals. Require strict interior footprint
    and signed distance matching the analytic floor gap (1 micrometre numerical
    matching tolerance). Wall/rim, held-object and ambiguous contacts stay strict.
    """
    specs = {o['id']: o for o in contract['scene']['objects']}
    for name, target in contract['placements']:
        if name not in released or set(pair['pair']) != {name, target} or target not in specs:
            continue
        support = data['assets'][specs[target]['asset']]
        if specs[target]['asset'] not in ('bowl', 'small_bowl') or support['mass_kg'] != 0:
            continue
        state, floor_state = row['state'][name], row['state'][target]
        position = vector(floor_state['position_m'], 3)
        q = vector(floor_state['orientation_xyzw'], 4)
        if q[:3] != (0, 0, 0) or abs(q[3]) != 1:
            continue
        if math.dist(position, specs[target]['pose_m_xyzw'][:3]) > 1e-8:
            continue
        if any(c['pair'] in (['robot', name], [name, 'robot']) and c['distance_m'] <= 0
               for c in row['near_pairs']):
            continue
        asset = data['assets'][specs[name]['asset']]
        low, high = primitive_bounds(asset['components'], state['position_m'], state['orientation_xyzw'])
        interior = support['usable_interior_m']
        if not all(position[i]+interior[i][0] < low[i] and high[i] < position[i]+interior[i][1]
                   for i in (0, 1)):
            continue
        floor_gap = low[2]-(position[2]+interior[2][0])
        if math.isclose(pair['distance_m'], floor_gap, rel_tol=0, abs_tol=1e-6):
            return True
    return False
