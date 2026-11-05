"""Trusted, mesh-free MJCF coupling diagnostic; not a robot controller."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import pybullet as p


def probe_coupling() -> dict[str, object]:
    """Check whether MJCF joint equality survives 240 zero-gravity steps.

    Joint positions are radians. The synthetic bodies are not robot assets.
    A passing equality diagnostic would still not prove full MJCF support.
    """
    bodies = "".join(
        f'<body name="{side}" pos="0 {offset} 0">'
        f'<joint name="{side}_driver" type="hinge" axis="1 0 0" '
        'limited="true" range="0 0.8"/>'
        '<geom type="box" size="0.01 0.01 0.03" mass="0.1"/></body>'
        for side, offset in (("left", 0.1), ("right", -0.1))
    )
    xml = (
        '<mujoco model="coupling_probe"><compiler angle="radian"/>'
        '<worldbody><body name="base">'
        '<geom type="box" size="0.02 0.02 0.02"/>'
        + bodies
        + '</body></worldbody><tendon><fixed name="split">'
        '<joint joint="left_driver" coef="0.5"/>'
        '<joint joint="right_driver" coef="0.5"/></fixed></tendon>'
        '<equality><joint joint1="left_driver" joint2="right_driver" '
        'polycoef="0 1 0 0 0"/></equality>'
        '<actuator><position name="close" tendon="split" kp="100"/>'
        '</actuator></mujoco>'
    )
    with TemporaryDirectory(prefix="capguard-m6-") as directory:
        path = Path(directory) / "probe.xml"
        path.write_text(xml, encoding="utf-8")
        client = p.connect(p.DIRECT)
        try:
            body_ids = p.loadMJCF(str(path), physicsClientId=client)
            body = body_ids[0]
            joints = {
                p.getJointInfo(body, index, physicsClientId=client)[1].decode(): index
                for index in range(p.getNumJoints(body, physicsClientId=client))
            }
            for name, angle in (("left_driver", 0.2), ("right_driver", 0.6)):
                p.resetJointState(body, joints[name], angle, physicsClientId=client)
            for index in joints.values():
                p.setJointMotorControl2(
                    body, index, p.VELOCITY_CONTROL, force=0, physicsClientId=client
                )
            for _ in range(240):
                p.stepSimulation(physicsClientId=client)
            return {
                "bodies": len(body_ids),
                "constraints": p.getNumConstraints(physicsClientId=client),
                "driver_positions_after_240_steps": {
                    name: p.getJointState(body, joints[name], physicsClientId=client)[0]
                    for name in ("left_driver", "right_driver")
                },
            }
        finally:
            p.disconnect(client)


if __name__ == "__main__":
    print(json.dumps(probe_coupling(), sort_keys=True))
