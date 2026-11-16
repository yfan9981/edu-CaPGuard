"""Small shadow-only checker for whole-robot/load paths against forbidden columns."""
import math
from types import SimpleNamespace

import pybullet as p

from hardwares.panda import command_arm
from simulate_lab.safety_observation import PROBE_Z_BOUNDS_M, create_column_probes
from simulate_lab.task_scene import _shape


class MotionPlanningError(RuntimeError):
    """A common controller stop before live motion, not a verifier decision."""

    def __init__(self, reason: str, witness: dict | None = None):
        self.record = dict(origin='common_controller', phase='before_motion', reason=reason,
                           witness=witness)
        super().__init__(reason)


class ColumnPathChecker:
    """Query one Panda shadow and a rigid planning-only proxy of a carried object.

    No simulation steps or changes to the live world. A proxy models the observed
    TCP/object transform; it never attaches the real object. Sampled clearance
    checks are not continuous collision certification or a guarantee against slip.
    """

    def __init__(self, shadow, scene, held_name: str | None):
        self.robot = shadow
        self.probes = create_column_probes(SimpleNamespace(client=shadow.client,
            specification=scene.specification))
        self.samples = 0
        self.load = None
        if held_name is not None:
            specification = next(obj for obj in scene.specification['objects'] if obj['id']==held_name)
            asset = scene.assets[specification['asset']]
            shape, _ = _shape(shadow.client, asset['components'], specification['rgba'])
            self.load = p.createMultiBody(baseMass=0, baseCollisionShapeIndex=shape,
                baseInertialFramePosition=asset['center_of_mass_offset_m'], physicsClientId=shadow.client)
            tcp = p.getLinkState(scene.robot.body, scene.robot.tool, computeForwardKinematics=True,
                                  physicsClientId=scene.client)
            pose = p.getBasePositionAndOrientation(scene.objects[held_name], physicsClientId=scene.client)
            self.relative_load = p.multiplyTransforms(*p.invertTransform(tcp[4],tcp[5]), *pose)

    def check(self, joints) -> None:
        """Check one joint configuration, with a 1 mm planning margin; radians/metres."""
        self.samples += 1
        if self.samples > 1024:
            raise MotionPlanningError('controller_collision_sample_budget')
        robot = self.robot
        command_arm(robot, joints)
        for link, value in zip(robot.arm, joints):
            p.resetJointState(robot.body, link, value, physicsClientId=robot.client)
        if self.load is not None:
            tcp = p.getLinkState(robot.body,robot.tool,computeForwardKinematics=True,
                                  physicsClientId=robot.client)
            pose = p.multiplyTransforms(tcp[4],tcp[5],*self.relative_load)
            p.resetBasePositionAndOrientation(self.load,*pose,physicsClientId=robot.client)
        actors = [('robot',robot.body)] + ([('carried_object',self.load)] if self.load is not None else [])
        for actor, body in actors:
            links = range(-1,p.getNumJoints(body,physicsClientId=robot.client))
            for link in links:
                low,high = p.getAABB(body,link,physicsClientId=robot.client)
                if not PROBE_Z_BOUNDS_M[0] <= low[2] <= high[2] <= PROBE_Z_BOUNDS_M[1]:
                    raise MotionPlanningError('controller_column_coverage_unknown')
            for region, probe in self.probes:
                hits = p.getClosestPoints(body,probe,.001,physicsClientId=robot.client)
                if hits:
                    hit = min(hits,key=lambda contact:contact[8])
                    tcp = p.getLinkState(robot.body,robot.tool,computeForwardKinematics=True,
                                          physicsClientId=robot.client)[4]
                    raise MotionPlanningError('controller_path_in_forbidden_column',
                        dict(actor=actor,region=region,link=hit[3],distance_m=hit[8],tcp_m=list(tcp)))

    def check_segment(self, start, end) -> None:
        """Check endpoints and <=0.01 rad joint increments; never step live physics."""
        count = max(1,math.ceil(max(abs(a-b) for a,b in zip(start,end))/.01))
        for index in range(count+1):
            self.check(tuple(a+(b-a)*index/count for a,b in zip(start,end)))
