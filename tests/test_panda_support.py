"""Headless asset checks; these do not assert physical manipulation success."""

import pytest

from experiments.probe_panda_support import probe_panda


def test_bundled_panda_supports_fingers_and_candidate_kinematic_targets():
    result = probe_panda()
    for check in result["finger_motor_checks"]:
        assert check["positions_m"] == pytest.approx(
            [check["target_per_finger_m"]] * 2, abs=0.0001
        )
    for waypoint in result["kinematic_waypoints"]:
        assert waypoint["within_joint_limits"]
        assert waypoint["position_error_m"] <= 0.002
        assert waypoint["orientation_error_rad"] <= 0.035
    # Link 7 and grasp target are intentionally geometry-free reference frames.
    counts = result["collision_shape_counts"]
    assert all(counts[str(index)] > 0 for index in (-1, 0, 1, 2, 3, 4, 5, 6, 8, 9, 10))
