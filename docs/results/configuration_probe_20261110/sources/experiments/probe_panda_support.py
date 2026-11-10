"""Trusted asset/kinematics audit only; no physical grasp is attempted."""

import json
import math
from pathlib import Path

import pybullet as p
import pybullet_data


def probe_panda() -> dict[str, object]:
    """Inspect bundled Panda in an isolated DIRECT world, using SI units.

    Joint resets below are kinematics diagnostics, not action execution.
    No table, ball or bowl is loaded; waypoint checks do not prove safe paths.
    """
    client = p.connect(p.DIRECT)
    try:
        path = Path(pybullet_data.getDataPath()) / "franka_panda/panda.urdf"
        body = p.loadURDF(str(path), useFixedBase=True, physicsClientId=client)
        infos = [
            p.getJointInfo(body, i, physicsClientId=client)
            for i in range(p.getNumJoints(body, physicsClientId=client))
        ]
        names = {info[1].decode(): info[0] for info in infos}
        links = {info[12].decode(): info[0] for info in infos}
        arm = [names[f"panda_joint{i}"] for i in range(1, 8)]
        fingers = [names[f"panda_finger_joint{i}"] for i in (1, 2)]
        tool = links["panda_grasptarget"]
        home = (0, -0.6, 0, -2.2, 0, 1.6, math.pi / 4)
        for index, value in zip(arm, home):
            p.resetJointState(body, index, value, physicsClientId=client)
        openings = []
        for target in (0.0375, 0.01, 0.0375):
            for index in arm:
                value = p.getJointState(body, index, physicsClientId=client)[0]
                p.setJointMotorControl2(
                    body, index, p.POSITION_CONTROL, targetPosition=value,
                    force=min(infos[index][10], 20), physicsClientId=client,
                )
            for index in fingers:
                p.setJointMotorControl2(
                    body, index, p.POSITION_CONTROL, targetPosition=target,
                    force=10, maxVelocity=0.05, physicsClientId=client,
                )
            for _ in range(480):
                p.stepSimulation(physicsClientId=client)
            positions = [
                p.getJointState(body, index, physicsClientId=client)[0]
                for index in fingers
            ]
            openings.append({"target_per_finger_m": target, "positions_m": positions})
        waypoints = []
        for target in (
            (0.40, -0.15, 0.20), (0.40, -0.15, 0.02),
            (0.40, -0.15, 0.25), (0.40, 0.15, 0.25),
            (0.40, 0.15, 0.16), (0.40, 0.15, 0.30),
        ):
            solution = p.calculateInverseKinematics(
                body, tool, target, (1, 0, 0, 0), maxNumIterations=200,
                residualThreshold=0.0001, physicsClientId=client,
            )
            for index, value in zip(arm, solution):
                p.resetJointState(body, index, value, physicsClientId=client)
            state = p.getLinkState(body, tool, computeForwardKinematics=True,
                                   physicsClientId=client)
            angle = 2 * math.acos(min(1.0, abs(state[5][0])))
            waypoints.append({
                "target_m": target,
                "position_error_m": math.dist(target, state[4]),
                "orientation_error_rad": angle,
                "within_joint_limits": all(
                    infos[index][8] <= value <= infos[index][9]
                    for index, value in zip(arm, solution)
                ),
                "joint_positions_rad": list(solution[:7]),
            })
        return {
            "joints": [{"name": info[1].decode(), "link": info[12].decode(),
                        "type": info[2], "lower": info[8], "upper": info[9],
                        "effort": info[10], "velocity": info[11]}
                       for info in infos],
            "collision_shape_counts": {
                str(index): len(p.getCollisionShapeData(body, index,
                                                       physicsClientId=client))
                for index in range(-1, len(infos))
            },
            "finger_motor_checks": openings,
            "kinematic_waypoints": waypoints,
        }
    finally:
        p.disconnect(client)


if __name__ == "__main__":
    print(json.dumps(probe_panda(), indent=2))
