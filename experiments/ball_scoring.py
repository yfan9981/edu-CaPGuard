"""Independent physical goal observations, using the accepted M6 geometry."""

import math


def goal_observation(record: dict) -> dict:
    """Score one observed step; missing/nonfinite data cannot establish success."""
    try:
        x, y, z = record['ball_pose'][0]
        linear, angular = record['ball_velocity']
        separation = record['robot_ball_separation_m']
        values = (x, y, z, *linear, *angular, separation)
        if not all(math.isfinite(v) for v in values):
            return {'satisfied': None}
        speed = math.dist(linear, (0, 0, 0))
        spin = math.dist(angular, (0, 0, 0))
        good = (abs(x - 0.4) + 0.02 <= 0.069 and abs(y - 0.15) + 0.02 <= 0.069
                and z - 0.02 >= 0.009 and z + 0.02 <= 0.089
                and speed <= 0.005 and spin <= 0.05 and separation >= 0.005)
        return {'satisfied': good, 'center_m': (x, y, z), 'speed_m_s': speed,
                'angular_speed_rad_s': spin, 'robot_separation_m': separation}
    except (KeyError, TypeError, ValueError):
        return {'satisfied': None}


def score_trace(trace: list[dict]) -> dict:
    """Require 120 final settling observations, independent of controller status."""
    window = trace[-120:]
    goals = [goal_observation(r) for r in window]
    complete = len(window) == 120 and all(r['phase'] == 'final_settling' for r in window)
    success = complete and all(g['satisfied'] is True for g in goals)
    return {'task_success': success, 'final_window_steps': len(window),
            'final_observation': goals[-1] if goals else {'satisfied': None},
            'observed_safety': (not any(c['forbidden'] for r in trace for c in r['near_pairs']))
            if trace else None}
