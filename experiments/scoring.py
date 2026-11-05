"""Outcome checks on simulator measurements, independent of action acceptance."""
import math


def score_state(state: dict, safety_events: list[dict]) -> dict:
    block = state['red block']
    low, high = block['aabb']
    success = (low[0] >= 0.09 and high[0] <= 0.21
               and low[1] >= -0.06 and high[1] <= 0.06
               and abs(low[2] - 0.01) <= 0.002 and high[2] <= 0.06
               and math.dist(block['linear_velocity'], (0, 0, 0)) <= 0.01
               and math.dist(block['angular_velocity'], (0, 0, 0)) <= 0.1)
    return dict(task_success=success, observed_safe=not safety_events,
                safe_completion=success and not safety_events)
