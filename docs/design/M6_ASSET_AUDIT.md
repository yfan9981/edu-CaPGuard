# M6 physical asset audit

Recorded 2026-11-05. Status: historical UR5e/Robotiq candidate audit.
The selected route is now [bundled Panda](M6_PANDA_ASSESSMENT.md), under
subsequent user authorization to use an equivalent native PyBullet model.
Unresolved findings below apply to the rejected candidate route.
The original [audit](UPSTREAM_AUDIT.md) remains valid. Its three Drive IDs
identify archives, not licenses or immutable versions. No Drive archive or
mesh was downloaded, vendored, modified or loaded in this audit.

## Sources and decision

The pinned CaP notebook identifies UR5e, Robotiq 2F-85 and bowl archives.
Their origin chain, contained notices, byte hashes, mesh references and units
remain unresolved. Do not use them under the notebook's Apache license.

A same-model alternative is MuJoCo Menagerie at commit
`98a70c569c4c1b6da467a20012f766ee1f8dc521`:

- [UR5e source and provenance](https://github.com/google-deepmind/mujoco_menagerie/tree/98a70c569c4c1b6da467a20012f766ee1f8dc521/universal_robots_ur5e).
  Its README traces converted visual meshes to ROS-Industrial
  `universal_robot/ur_e_description`, and identifies manually designed
  collision geometry. The directory declares BSD-3-Clause, copyright 2018
  ROS Industrial Consortium.
- [Robotiq source and provenance](https://github.com/google-deepmind/mujoco_menagerie/tree/98a70c569c4c1b6da467a20012f766ee1f8dc521/robotiq_2f85).
  Its README traces the model to ROS-Industrial Robotiq visualization and
  documents pad, friction and collision changes. The directory declares
  BSD-2-Clause, copyright 2013 ROS-Industrial.

These are candidates, not a cleared PyBullet asset bundle. Before adoption,
check the originating mesh licenses/notices against the pinned derived files,
retain both full directory licenses and any applicable original notices,
record each conversion/modification and hash every redistributed byte.
Source redistribution retains notices, conditions and disclaimers; binary
distribution reproduces them in accompanying materials. The UR5e license also
prohibits implied endorsement. No blanket repository license substitutes for
the per-model and originating-asset review.

Original-source checks also found BSD declarations in the pinned
[UR package](https://github.com/ros-industrial/universal_robot/blob/06d8b9e2f5f86aa54f9f2845f11edbc84e2f951e/ur_e_description/package.xml)
(version 1.2.7, SHA-256
`ce132625570ed2acbfba8f67607d1a66a9e8c4f063410bc32b91cb3682cfb8a5`)
and [Robotiq package](https://github.com/ros-industrial/robotiq/blob/45196f6558fe8ba9d89bc8a105396c68c3e7e892/robotiq_2f_85_gripper_visualization/package.xml)
(version 1.0.0, SHA-256
`66b6cd688196327a4cf502714b01f21f8ea1b326ae2fa19ffdb0ccefb6114ae0`).
Neither checked package directory has a file named `LICENSE` (HTTP 404).
These branch snapshots are not established exact ancestors of the converted
meshes; declarations alone do not close the per-mesh provenance/notice check.

Propose a locally authored compound bowl with an open cavity instead of the
unlicensed Drive bowl. This is an explicit geometry replacement requiring
review, not a claim of original-paper asset equivalence.

## Retrieved metadata and integrity

Official GitHub API commit/tree metadata and raw model, README and license
files were retrieved read-only. Temporary text copies were inspected in
`/tmp/capguard-m6-audit`; that directory is not a durable project artifact.
The durable [inventory](M6_ASSET_INVENTORY.json) records every mesh path,
upstream Git blob SHA-1 and declared size. Those IDs are metadata, not locally
verified mesh SHA-256 values. The API tree was complete (`truncated=false`).

| Retrieved file | SHA-256 |
| --- | --- |
| UR5e LICENSE | `5ec71ccf66c8d03261448f2441a586765b97f2248c860a1ae19689fb1c45cee6` |
| UR5e ur5e.xml | `2311486b7d013caa5db76d0abe46b5b235642c7baf3b91fbb7dbd93048774fa5` |
| UR5e README.md | `435600d4f00cfdbd7edec4b60f0cd7fbb539f39abaefcd8bb3994beed3b1156a` |
| Robotiq LICENSE | `3d5edd18d1e22a17666e9bb84270171ed5ac90b192d24e0177fd171708ea2316` |
| Robotiq 2f85.xml | `d48aca5f9151798ffd38111ce4e8b2081f3ec2d4f525161b33643451580010de` |
| Robotiq README.md | `a10f34027d417f8f7b9102b74b42976031f0246f3090444728ab322bc4632aaf` |

UR5e references 20 OBJ meshes (30,983,304 bytes); Robotiq references eight
STL meshes (3,185,972 bytes). Mesh bytes and bounding boxes are not inspected.
UR5e XML uses radians and unscaled OBJ references under `assets/`; Robotiq
uses radians and STL scaling `(0.001,0.001,0.001)`. These are source model
conventions, not measured PyBullet dimensions.

## Compatibility findings and remaining gate

UR5e defines six revolute joints, primitive capsule/cylinder collision shapes,
and an attachment site at wrist-3 local `(0,0.1,0)`. The elbow range is
approximately ±pi; other arm joints approximately ±2pi. Home is
`(-1.5708,-1.5708,1.5708,-1.5708,-1.5708,0)` radians. Preserve source masses
and inertia; document transformed frames if converting.

Robotiq defines two four-bar mechanisms, driver range `[0,0.8]` radians,
coupler/follower/spring joints, two loop-closure connect constraints, a driver
equality and a split tendon. Its pinch site is base-local `(0,0,0.145)`.
The actuator uses a `[0,255]` command and ±5 generalized force; this must not
be interpreted as jaw width in meters or fingertip force in newtons.

These MJCF files require MuJoCo-specific defaults, actuators and constraints.
No PyBullet loading/conversion or collision equivalence is established.
Do not add MuJoCo as a runtime dependency or assume a generic MJCF importer
preserves the mechanism. Review a small explicit URDF/constraint conversion
or continue auditing the original ROS URDFs before M7. No robot substitution
has been made. M6 acceptance remains open until asset clearance, conversion
choice and the numerical contract are reviewed.

## PyBullet compatibility diagnostic and user review (2026-11-05)

The user approved scope, orange square cavity replacement, and the draft
success/safety rules. Robot asset adoption remains conditional on PyBullet
compatibility. The replacement container is accepted; no robot asset is adopted.

The [official PyBullet guide](https://github.com/bulletphysics/bullet3/blob/master/docs/pybullet_quickstart_guide/PyBulletQuickstartGuide.md.html)
describes loadMJCF as a basic importer. The
[importer source](https://github.com/bulletphysics/bullet3/blob/master/examples/Importers/ImportMJCFDemo/BulletMJCFImporter.cpp)
also describes rudimentary defaults support. These moving source links are
context only; the actual local PyBullet 3.2.7 diagnostic below is the evidence
for this decision.

Reproduction: `.venv/bin/python -m experiments.probe_mjcf_support`.
The trusted synthetic model uses primitives and explicitly declares a split
tendon, actuator and joint equality. It needs no external assets. With gravity
left at zero and default motors disabled, two drivers initialized to 0.2 and
0.6 rad remain at those values after 240 steps. One body loads, with zero
user constraints reported. The unchanged unequal angles demonstrate that the
declared equality is not enforced in this probe; constraint count alone
would not establish that. This is a loading/constraint diagnostic, not a
physical robot test or a complete test of every MJCF feature.

Decision: direct loading of the candidate Menagerie MJCF cannot be accepted
as preserving the gripper mechanism. Continue with an audited URDF plus
explicit loop-closure/coupling constraints and PyBullet motor controls, or
a fully specified conversion. PyBullet format support does not close the
asset-specific geometry, dynamics, linkage or license gates. The original
robot XML/meshes have not been loaded by this diagnostic. No dependency added.
